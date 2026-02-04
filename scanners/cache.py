"""
Cache Manager for scan results using Redis
"""
import redis
import json
import hashlib
from typing import Optional, Dict, List
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


class CacheManager:
    """Manage scan result caching with Redis"""

    def __init__(self, redis_url: str = "redis://localhost:6379/0", ttl_days: int = 30):
        try:
            self.redis_client = redis.from_url(
                redis_url,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5
            )
            # Test connection
            self.redis_client.ping()
            self.connected = True
            logger.info("Connected to Redis cache")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self.redis_client = None
            self.connected = False

        self.ttl_days = ttl_days

    def get_cache_key(self, domain: str, industry: Optional[str] = None) -> str:
        """Generate consistent cache key for a domain+industry combination"""
        key_data = f"{domain.lower().strip()}:{industry or 'none'}"
        key_hash = hashlib.md5(key_data.encode()).hexdigest()
        return f"scan:{key_hash}"

    def get(self, domain: str, industry: Optional[str] = None) -> Optional[Dict]:
        """
        Retrieve cached scan result

        Args:
            domain: Domain that was scanned
            industry: Industry filter used

        Returns:
            Cached result dict or None if not found/expired
        """
        if not self.connected:
            return None

        cache_key = self.get_cache_key(domain, industry)

        try:
            cached_data = self.redis_client.get(cache_key)
            if cached_data:
                result = json.loads(cached_data)

                # Check if still valid
                cached_at = datetime.fromisoformat(result['cached_at'])
                age = datetime.utcnow() - cached_at

                if age < timedelta(days=self.ttl_days):
                    logger.info(f"Cache hit for {domain} (age: {age.days} days)")
                    return result['data']
                else:
                    # Expired, delete it
                    self.redis_client.delete(cache_key)
                    logger.debug(f"Cache expired for {domain}")

        except Exception as e:
            logger.error(f"Error retrieving from cache: {e}")

        return None

    def set(self, domain: str, result: Dict, industry: Optional[str] = None) -> bool:
        """
        Cache scan result

        Args:
            domain: Domain that was scanned
            result: Scan result to cache
            industry: Industry filter used

        Returns:
            True if cached successfully
        """
        if not self.connected:
            return False

        cache_key = self.get_cache_key(domain, industry)

        try:
            cache_data = {
                'cached_at': datetime.utcnow().isoformat(),
                'domain': domain,
                'industry': industry,
                'data': result
            }

            # Cache with TTL
            self.redis_client.setex(
                cache_key,
                timedelta(days=self.ttl_days),
                json.dumps(cache_data)
            )

            logger.info(f"Cached result for {domain}")
            return True

        except Exception as e:
            logger.error(f"Error caching result: {e}")
            return False

    def bulk_check(self, domains: List[str], industry: Optional[str] = None) -> Dict[str, Optional[Dict]]:
        """
        Check cache for multiple domains at once

        Args:
            domains: List of domains to check
            industry: Industry filter

        Returns:
            Dict mapping domain -> cached result (or None if not cached)
        """
        if not self.connected:
            return {domain: None for domain in domains}

        results = {}

        try:
            # Build pipeline for efficient bulk retrieval
            pipeline = self.redis_client.pipeline()
            cache_keys = []

            for domain in domains:
                cache_key = self.get_cache_key(domain, industry)
                cache_keys.append((domain, cache_key))
                pipeline.get(cache_key)

            # Execute pipeline
            cached_values = pipeline.execute()

            # Process results
            for (domain, cache_key), cached_data in zip(cache_keys, cached_values):
                if cached_data:
                    try:
                        result = json.loads(cached_data)
                        cached_at = datetime.fromisoformat(result['cached_at'])
                        age = datetime.utcnow() - cached_at

                        if age < timedelta(days=self.ttl_days):
                            results[domain] = result['data']
                        else:
                            # Expired
                            results[domain] = None
                            self.redis_client.delete(cache_key)
                    except Exception as e:
                        logger.error(f"Error parsing cached data for {domain}: {e}")
                        results[domain] = None
                else:
                    results[domain] = None

            hits = sum(1 for v in results.values() if v is not None)
            logger.info(f"Bulk cache check: {hits}/{len(domains)} hits")

        except Exception as e:
            logger.error(f"Error in bulk cache check: {e}")
            results = {domain: None for domain in domains}

        return results

    def delete(self, domain: str, industry: Optional[str] = None) -> bool:
        """Delete cached result for a domain"""
        if not self.connected:
            return False

        cache_key = self.get_cache_key(domain, industry)

        try:
            deleted = self.redis_client.delete(cache_key)
            return deleted > 0
        except Exception as e:
            logger.error(f"Error deleting from cache: {e}")
            return False

    def clear_all(self) -> bool:
        """Clear all cached scan results (use with caution)"""
        if not self.connected:
            return False

        try:
            # Find all scan:* keys
            keys = self.redis_client.keys("scan:*")
            if keys:
                self.redis_client.delete(*keys)
                logger.info(f"Cleared {len(keys)} cached results")
            return True
        except Exception as e:
            logger.error(f"Error clearing cache: {e}")
            return False

    def get_stats(self) -> Dict:
        """Get cache statistics"""
        if not self.connected:
            return {'connected': False}

        try:
            info = self.redis_client.info('stats')
            keyspace = self.redis_client.info('keyspace')

            # Count scan keys
            scan_keys = len(self.redis_client.keys("scan:*"))

            return {
                'connected': True,
                'total_scan_keys': scan_keys,
                'keyspace_hits': info.get('keyspace_hits', 0),
                'keyspace_misses': info.get('keyspace_misses', 0),
                'hit_rate': info.get('keyspace_hits', 0) / max(
                    info.get('keyspace_hits', 0) + info.get('keyspace_misses', 1), 1
                ),
                'used_memory_mb': info.get('used_memory', 0) / 1024 / 1024,
                'db_keys': keyspace.get('db0', {}).get('keys', 0) if keyspace else 0
            }
        except Exception as e:
            logger.error(f"Error getting cache stats: {e}")
            return {'connected': False, 'error': str(e)}


# Global cache instance
_cache_manager = None


def get_cache_manager(redis_url: str = "redis://localhost:6379/0", ttl_days: int = 30) -> CacheManager:
    """Get or create global cache manager instance"""
    global _cache_manager
    if _cache_manager is None:
        _cache_manager = CacheManager(redis_url=redis_url, ttl_days=ttl_days)
    return _cache_manager
