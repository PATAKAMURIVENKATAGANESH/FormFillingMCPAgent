"""
Shared types and data models for the AI Form Filling Agent.

This module defines common data structures used across all MCP servers
for consistent communication and data exchange.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field, HttpUrl


class Priority(str, Enum):
    """Priority levels for tasks and processes."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class ProcessStatus(str, Enum):
    """Status of a form filling process."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    WAITING_USER_INPUT = "waiting_user_input"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class DocumentType(str, Enum):
    """Types of documents commonly required."""
    PHOTO = "photo"
    SIGNATURE = "signature"
    ADDRESS_PROOF = "address_proof"
    ID_PROOF = "id_proof"
    INCOME_PROOF = "income_proof"
    AGE_PROOF = "age_proof"
    EDUCATION_CERTIFICATE = "education_certificate"
    OTHER = "other"


class Document(BaseModel):
    """Represents a document required for form filling."""
    type: DocumentType
    name: str
    description: str
    required: bool = True
    format_requirements: Optional[str] = None
    size_limit: Optional[str] = None
    file_path: Optional[str] = None
    uploaded: bool = False


class FormField(BaseModel):
    """Represents a field in a form."""
    name: str
    type: str  # text, email, phone, select, file, etc.
    label: str
    required: bool = True
    placeholder: Optional[str] = None
    options: Optional[List[str]] = None  # For select fields
    validation_pattern: Optional[str] = None
    help_text: Optional[str] = None
    value: Optional[str] = None
    filled: bool = False


class WebsiteInfo(BaseModel):
    """Information about a government website."""
    name: str
    url: HttpUrl
    description: str
    department: str
    state: Optional[str] = None
    services: List[str]
    reliability_score: float = Field(ge=0.0, le=1.0, default=0.8)
    last_verified: Optional[datetime] = None


class ProcessRequirement(BaseModel):
    """Requirements for a specific government process."""
    process_name: str
    description: str
    documents_required: List[Document]
    eligibility_criteria: List[str]
    fees: Optional[str] = None
    processing_time: Optional[str] = None
    important_notes: List[str] = Field(default_factory=list)


class ResearchResult(BaseModel):
    """Result from the research agent."""
    query: str
    process_info: ProcessRequirement
    official_websites: List[WebsiteInfo]
    step_by_step_guide: List[str]
    estimated_time: Optional[str] = None
    difficulty_level: Priority = Priority.MEDIUM
    alternative_methods: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)


class UserInput(BaseModel):
    """User input for form filling."""
    field_name: str
    value: str
    confidence: float = Field(ge=0.0, le=1.0, default=1.0)
    source: str = "user"  # user, auto_filled, document_extracted


class FormSession(BaseModel):
    """Represents an active form filling session."""
    session_id: str
    website_url: HttpUrl
    form_name: str
    fields: List[FormField]
    documents: List[Document]
    current_step: int = 0
    total_steps: int = 1
    status: ProcessStatus = ProcessStatus.PENDING
    user_inputs: List[UserInput] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
    last_activity: datetime = Field(default_factory=datetime.now)


class AutomationAction(BaseModel):
    """Represents an automation action."""
    action_type: str  # click, type, select, upload, wait, etc.
    target: str  # CSS selector, XPath, or element description
    value: Optional[str] = None
    description: str
    timeout: int = 30000
    required_confirmation: bool = False


class AutomationResult(BaseModel):
    """Result of an automation action or sequence."""
    success: bool
    session_id: str
    actions_performed: List[AutomationAction]
    current_page_url: Optional[str] = None
    screenshot_path: Optional[str] = None
    error_message: Optional[str] = None
    next_required_action: Optional[str] = None
    completed_at: datetime = Field(default_factory=datetime.now)


class WorkflowStep(BaseModel):
    """A step in the overall workflow."""
    step_id: str
    name: str
    description: str
    agent_type: str  # research, automation, coordinator
    prerequisites: List[str] = Field(default_factory=list)
    status: ProcessStatus = ProcessStatus.PENDING
    result: Optional[Dict[str, Any]] = None
    created_at: datetime = Field(default_factory=datetime.now)


class Workflow(BaseModel):
    """Complete workflow for a form filling process."""
    workflow_id: str
    user_request: str
    research_result: Optional[ResearchResult] = None
    form_sessions: List[FormSession] = Field(default_factory=list)
    current_step: int = 0
    steps: List[WorkflowStep] = Field(default_factory=list)
    status: ProcessStatus = ProcessStatus.PENDING
    created_at: datetime = Field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None


class MCPMessage(BaseModel):
    """Standard message format for inter-agent communication."""
    sender: str
    recipient: str
    message_type: str
    payload: Dict[str, Any]
    timestamp: datetime = Field(default_factory=datetime.now)
    correlation_id: Optional[str] = None


# Common validation functions
def validate_indian_phone(phone: str) -> bool:
    """Validate Indian phone number format."""
    import re
    pattern = r'^(\+91|91)?[6-9]\d{9}$'
    return bool(re.match(pattern, phone.replace(' ', '').replace('-', '')))


def validate_pan_number(pan: str) -> bool:
    """Validate PAN number format."""
    import re
    pattern = r'^[A-Z]{5}[0-9]{4}[A-Z]{1}$'
    return bool(re.match(pattern, pan.upper()))


def validate_aadhar_number(aadhar: str) -> bool:
    """Validate Aadhar number format."""
    import re
    pattern = r'^\d{4}\s?\d{4}\s?\d{4}$'
    cleaned = aadhar.replace(' ', '')
    return bool(re.match(r'^\d{12}$', cleaned))
