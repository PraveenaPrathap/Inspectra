from sqlalchemy import Column, DateTime, DECIMAL, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, nullable=False, index=True)
    password_hash = Column(Text, nullable=False)
    role = Column(String(50), nullable=False, default="developer")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    repositories = relationship("Repository", back_populates="owner", cascade="all, delete")


class Repository(Base):
    __tablename__ = "repositories"

    repository_id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    repository_url = Column(Text, nullable=False)
    repository_name = Column(String(150), nullable=True)
    owner_name = Column(String(100), nullable=True)
    language = Column(String(100), nullable=True)
    submitted_date = Column(DateTime(timezone=True), server_default=func.now())

    owner = relationship("User", back_populates="repositories")
    github_data = relationship("GitHubData", back_populates="repository", cascade="all, delete", uselist=False)
    analysis_results = relationship("AnalysisResult", back_populates="repository", cascade="all, delete")
    reports = relationship("Report", back_populates="repository", cascade="all, delete")


class GitHubData(Base):
    __tablename__ = "github_data"

    github_data_id = Column(Integer, primary_key=True, index=True)
    repository_id = Column(Integer, ForeignKey("repositories.repository_id", ondelete="CASCADE"), nullable=False)

    total_commits = Column(Integer, nullable=False, default=0)
    total_contributors = Column(Integer, nullable=False, default=0)
    total_branches = Column(Integer, nullable=False, default=0)

    commits_data = Column(JSONB, nullable=True)
    contributors_data = Column(JSONB, nullable=True)
    branches_data = Column(JSONB, nullable=True)
    readme_content = Column(Text, nullable=True)
    file_tree = Column(JSONB, nullable=True)

    collected_at = Column(DateTime(timezone=True), server_default=func.now())

    repository = relationship("Repository", back_populates="github_data")


class AnalysisResult(Base):
    __tablename__ = "analysis_results"

    analysis_id = Column(Integer, primary_key=True, index=True)
    repository_id = Column(Integer, ForeignKey("repositories.repository_id", ondelete="CASCADE"), nullable=False)

    contribution_score = Column(DECIMAL(5, 2), nullable=True)
    code_quality_score = Column(DECIMAL(5, 2), nullable=True)
    security_score = Column(DECIMAL(5, 2), nullable=True)
    final_score = Column(DECIMAL(5, 2), nullable=True)
    risk_level = Column(String(50), nullable=True)
    analyzed_date = Column(DateTime(timezone=True), server_default=func.now())

    repository = relationship("Repository", back_populates="analysis_results")
    findings = relationship("Finding", back_populates="analysis_result", cascade="all, delete")


class Finding(Base):
    __tablename__ = "findings"

    finding_id = Column(Integer, primary_key=True, index=True)
    analysis_id = Column(Integer, ForeignKey("analysis_results.analysis_id", ondelete="CASCADE"), nullable=False)

    category = Column(String(50), nullable=True)
    severity = Column(String(50), nullable=True)
    title = Column(String(200), nullable=True)
    description = Column(Text, nullable=True)
    recommendation = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    analysis_result = relationship("AnalysisResult", back_populates="findings")


class Report(Base):
    __tablename__ = "reports"

    report_id = Column(Integer, primary_key=True, index=True)
    repository_id = Column(Integer, ForeignKey("repositories.repository_id", ondelete="CASCADE"), nullable=False)

    report_title = Column(String(200), nullable=True)
    summary = Column(Text, nullable=True)
    generated_date = Column(DateTime(timezone=True), server_default=func.now())

    repository = relationship("Repository", back_populates="reports")
