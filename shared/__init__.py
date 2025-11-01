"""
Shared module for AI Form Filling Agent.

This module provides common types, utilities, and constants
used across all MCP servers in the system.
"""

from .types import *
from .utils import *

__all__ = [
    # Types
    'Priority', 'ProcessStatus', 'DocumentType', 'Document', 'FormField',
    'WebsiteInfo', 'ProcessRequirement', 'ResearchResult', 'UserInput',
    'FormSession', 'AutomationAction', 'AutomationResult', 'WorkflowStep',
    'Workflow', 'MCPMessage',
    
    # Validation functions
    'validate_indian_phone', 'validate_pan_number', 'validate_aadhar_number',
    
    # Utilities
    'Logger', 'ConfigManager', 'WebUtils', 'FileManager', 'TextProcessor',
    'ValidationUtils', 'rate_limit', 'generate_session_id', 'generate_correlation_id'
]
