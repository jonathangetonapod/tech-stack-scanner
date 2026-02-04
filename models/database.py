"""
Database models for Tech Stack Scanner
"""
from sqlalchemy import Column, String, Integer, DateTime, JSON, Boolean, Float, Text, create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import uuid

Base = declarative_base()


class Batch(Base):
    """Batch scan tracking"""
    __tablename__ = "batches"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # User tracking
    user_id = Column(String, index=True)  # From API key

    # Progress tracking
    total_count = Column(Integer, nullable=False)
    completed_count = Column(Integer, default=0, nullable=False)
    failed_count = Column(Integer, default=0, nullable=False)

    # Status: queued, processing, completed, failed
    status = Column(String, default="queued", nullable=False, index=True)
    progress_percent = Column(Float, default=0.0, nullable=False)

    # Configuration
    scan_type = Column(String, default="balanced", nullable=False)
    industry_filter = Column(String, nullable=True)

    # Results
    results_file_url = Column(String, nullable=True)  # Path to generated CSV

    def __repr__(self):
        return f"<Batch {self.id} status={self.status} progress={self.progress_percent}%>"


class ScanResult(Base):
    """Individual scan result"""
    __tablename__ = "scan_results"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    batch_id = Column(String, index=True, nullable=True)  # Null for single scans

    # Domain info
    domain = Column(String, index=True, nullable=False)
    company_name = Column(String, nullable=True)
    industry = Column(String, nullable=True)

    # Scan metadata
    scanned_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    scan_duration_ms = Column(Integer, nullable=True)
    success = Column(Boolean, default=True, nullable=False, index=True)
    error_message = Column(Text, nullable=True)

    # Results stored as JSON
    detected_technologies = Column(JSON, nullable=True)
    automation_report = Column(JSON, nullable=True)
    scan_summary = Column(JSON, nullable=True)

    # Cache management
    cache_key = Column(String, index=True, nullable=False)
    cached_until = Column(DateTime, nullable=True)

    def __repr__(self):
        return f"<ScanResult {self.domain} success={self.success}>"


class FailedScan(Base):
    """Track failed scans for retry logic"""
    __tablename__ = "failed_scans"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    batch_id = Column(String, index=True, nullable=False)

    domain = Column(String, nullable=False)
    error_message = Column(Text, nullable=False)

    retry_count = Column(Integer, default=0, nullable=False)
    failed_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_retry_at = Column(DateTime, nullable=True)

    def __repr__(self):
        return f"<FailedScan {self.domain} retries={self.retry_count}>"


# Database session management
def get_db_engine(database_url: str):
    """Create database engine"""
    return create_engine(
        database_url,
        pool_size=20,
        max_overflow=40,
        pool_pre_ping=True,
        echo=False
    )


def get_session_maker(engine):
    """Create session maker"""
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_database(database_url: str):
    """Initialize database tables"""
    engine = get_db_engine(database_url)
    Base.metadata.create_all(engine)
    return engine


def get_db_session(session_maker):
    """Get database session (use as context manager)"""
    session = session_maker()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
