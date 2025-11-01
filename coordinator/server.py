"""
Coordinator MCP Server

This server orchestrates the complete form filling workflow by coordinating
between the Research Agent and Automation Agent. It provides high-level
workflow management and user interaction.
"""

import asyncio
import json
from datetime import datetime
from typing import Any, Dict, List, Optional

from mcp.server.fastmcp import FastMCP
from mcp.types import TextContent

# Import shared modules
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared import (
    Logger, ConfigManager, FileManager, TextProcessor, ValidationUtils,
    Workflow, WorkflowStep, ResearchResult, AutomationResult, FormSession,
    ProcessStatus, DocumentType, UserInput, generate_session_id, generate_correlation_id
)

# Initialize configuration and logging
config = ConfigManager()
logger = Logger.setup_logger("coordinator", config.get("LOG_LEVEL", "INFO"))

# Create the MCP server
mcp = FastMCP(
    name="Form Filling Coordinator",
    instructions="Orchestrate complete form filling workflows by coordinating research and automation agents."
)

# Global workflow storage
active_workflows = {}
file_manager = FileManager()


@mcp.tool()
async def start_government_application_workflow(
    user_request: str,
    user_location: str = "India",
    preferred_documents: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Start a complete government application workflow from user request.
    
    Args:
        user_request: Natural language request (e.g., "I need to apply for a PAN card")
        user_location: User's location for jurisdiction-specific processes
        preferred_documents: Optional list of documents user has available
    
    Returns:
        Workflow ID and initial research results
    """
    try:
        workflow_id = generate_session_id()
        correlation_id = generate_correlation_id()
        
        logger.info(f"Starting workflow {workflow_id} for request: {user_request}")
        
        # Create initial workflow
        workflow = Workflow(
            workflow_id=workflow_id,
            correlation_id=correlation_id,
            title=f"Government Application: {user_request}",
            description=f"Complete workflow for: {user_request}",
            steps=[],
            status=ProcessStatus.IN_PROGRESS,
            user_inputs=[]
        )
        
        # Step 1: Research the process
        research_step = WorkflowStep(
            step_id="research",
            name="Process Research",
            description="Research government process requirements and procedures",
            agent="research_agent",
            status=ProcessStatus.IN_PROGRESS,
            data={"user_request": user_request, "location": user_location}
        )
        workflow.steps.append(research_step)
        
        # Store workflow
        active_workflows[workflow_id] = workflow
        
        # Call research agent (simulated - in real implementation, call actual MCP server)
        research_result = await _call_research_agent(
            "research_government_process",
            {
                "user_request": user_request,
                "location": user_location,
                "detailed_analysis": True
            }
        )
        
        # Update research step
        research_step.status = ProcessStatus.COMPLETED
        research_step.result = research_result
        
        # Plan next steps based on research
        next_steps = await _plan_workflow_steps(workflow, research_result, preferred_documents)
        workflow.steps.extend(next_steps)
        
        return {
            "success": True,
            "workflow_id": workflow_id,
            "correlation_id": correlation_id,
            "title": workflow.title,
            "research_completed": True,
            "research_result": research_result,
            "total_steps": len(workflow.steps),
            "next_step": _get_next_pending_step(workflow),
            "estimated_time": _estimate_workflow_time(workflow),
            "required_documents": _extract_required_documents(research_result)
        }
        
    except Exception as e:
        logger.error(f"Error starting workflow: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": "Failed to start government application workflow"
        }


@mcp.tool()
async def execute_next_workflow_step(workflow_id: str, user_inputs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Execute the next pending step in the workflow.
    
    Args:
        workflow_id: Active workflow ID
        user_inputs: Optional user inputs for the step
    
    Returns:
        Result of step execution and next step information
    """
    try:
        workflow = active_workflows.get(workflow_id)
        if not workflow:
            return {"success": False, "error": "Workflow not found"}
        
        # Get next pending step
        next_step = _get_next_pending_step(workflow)
        if not next_step:
            return {
                "success": True,
                "workflow_completed": True,
                "message": "No more steps to execute"
            }
        
        logger.info(f"Executing step {next_step.step_id} in workflow {workflow_id}")
        
        # Add user inputs if provided
        if user_inputs:
            user_input = UserInput(
                field_name="step_inputs",
                value=user_inputs,
                input_type="step_data",
                timestamp=datetime.now()
            )
            workflow.user_inputs.append(user_input)
            next_step.data.update(user_inputs)
        
        # Execute step based on agent
        next_step.status = ProcessStatus.IN_PROGRESS
        
        if next_step.agent == "research_agent":
            result = await _execute_research_step(next_step)
        elif next_step.agent == "automation_agent":
            result = await _execute_automation_step(next_step)
        elif next_step.agent == "coordinator":
            result = await _execute_coordinator_step(next_step)
        else:
            result = {"success": False, "error": f"Unknown agent: {next_step.agent}"}
        
        # Update step with result
        next_step.result = result
        next_step.status = ProcessStatus.COMPLETED if result.get("success") else ProcessStatus.FAILED
        
        # Get next pending step after execution
        upcoming_step = _get_next_pending_step(workflow)
        
        return {
            "success": result.get("success", True),
            "workflow_id": workflow_id,
            "completed_step": {
                "step_id": next_step.step_id,
                "name": next_step.name,
                "status": next_step.status,
                "result": result
            },
            "next_step": upcoming_step.model_dump() if upcoming_step else None,
            "workflow_progress": _calculate_workflow_progress(workflow),
            "requires_user_input": _step_requires_user_input(upcoming_step) if upcoming_step else False
        }
        
    except Exception as e:
        logger.error(f"Error executing workflow step: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@mcp.tool()
async def provide_user_input(
    workflow_id: str,
    input_data: Dict[str, Any],
    input_type: str = "form_data"
) -> Dict[str, Any]:
    """
    Provide user input required for workflow continuation.
    
    Args:
        workflow_id: Active workflow ID
        input_data: User input data
        input_type: Type of input (form_data, otp, documents, confirmation)
    
    Returns:
        Confirmation of input received and next steps
    """
    try:
        workflow = active_workflows.get(workflow_id)
        if not workflow:
            return {"success": False, "error": "Workflow not found"}
        
        logger.info(f"Received user input for workflow {workflow_id}: {input_type}")
        
        # Store user input
        user_input = UserInput(
            field_name=input_type,
            value=input_data,
            input_type=input_type,
            timestamp=datetime.now()
        )
        workflow.user_inputs.append(user_input)
        
        # Update current step with user input
        current_step = _get_current_step(workflow)
        if current_step:
            current_step.data.update(input_data)
        
        return {
            "success": True,
            "workflow_id": workflow_id,
            "input_received": input_type,
            "message": "User input received successfully",
            "ready_to_continue": True
        }
        
    except Exception as e:
        logger.error(f"Error providing user input: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@mcp.tool()
async def get_workflow_status(workflow_id: str) -> Dict[str, Any]:
    """
    Get the current status of a workflow.
    
    Args:
        workflow_id: Workflow ID to check
    
    Returns:
        Complete workflow status and progress information
    """
    try:
        workflow = active_workflows.get(workflow_id)
        if not workflow:
            return {"success": False, "error": "Workflow not found"}
        
        # Calculate progress
        progress = _calculate_workflow_progress(workflow)
        
        # Get current and next steps
        current_step = _get_current_step(workflow)
        next_step = _get_next_pending_step(workflow)
        
        # Get required user inputs
        required_inputs = _get_required_user_inputs(workflow)
        
        return {
            "success": True,
            "workflow_id": workflow_id,
            "title": workflow.title,
            "status": workflow.status,
            "progress": progress,
            "total_steps": len(workflow.steps),
            "completed_steps": len([s for s in workflow.steps if s.status == ProcessStatus.COMPLETED]),
            "current_step": current_step.model_dump() if current_step else None,
            "next_step": next_step.model_dump() if next_step else None,
            "required_inputs": required_inputs,
            "user_inputs_provided": len(workflow.user_inputs),
            "estimated_completion": _estimate_remaining_time(workflow)
        }
        
    except Exception as e:
        logger.error(f"Error getting workflow status: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@mcp.tool()
async def upload_workflow_document(
    workflow_id: str,
    document_path: str,
    document_type: str,
    document_name: str = ""
) -> Dict[str, Any]:
    """
    Upload a document for use in the workflow.
    
    Args:
        workflow_id: Active workflow ID
        document_path: Path to the document file
        document_type: Type of document (identity, address, photo, etc.)
        document_name: Human-readable name for the document
    
    Returns:
        Confirmation of document upload and processing
    """
    try:
        workflow = active_workflows.get(workflow_id)
        if not workflow:
            return {"success": False, "error": "Workflow not found"}
        
        logger.info(f"Uploading document for workflow {workflow_id}: {document_type}")
        
        # Validate document
        validation_result = await _validate_document(document_path, document_type)
        if not validation_result["valid"]:
            return {
                "success": False,
                "error": "Document validation failed",
                "details": validation_result
            }
        
        # Process and store document
        processed_doc = await _process_document(document_path, document_type, document_name)
        
        # Add to workflow
        document_input = UserInput(
            field_name="document_upload",
            value={
                "document_type": document_type,
                "document_name": document_name,
                "file_path": document_path,
                "processed_info": processed_doc
            },
            input_type="document",
            timestamp=datetime.now()
        )
        workflow.user_inputs.append(document_input)
        
        return {
            "success": True,
            "workflow_id": workflow_id,
            "document_uploaded": document_type,
            "document_info": processed_doc,
            "message": "Document uploaded and processed successfully"
        }
        
    except Exception as e:
        logger.error(f"Error uploading document: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@mcp.tool()
async def complete_automated_application(
    workflow_id: str,
    confirm_submission: bool = True,
    review_before_submit: bool = True
) -> Dict[str, Any]:
    """
    Complete the automated application process.
    
    Args:
        workflow_id: Active workflow ID
        confirm_submission: Whether to ask for final confirmation
        review_before_submit: Whether to show review before submission
    
    Returns:
        Result of the complete application process
    """
    try:
        workflow = active_workflows.get(workflow_id)
        if not workflow:
            return {"success": False, "error": "Workflow not found"}
        
        logger.info(f"Completing automated application for workflow {workflow_id}")
        
        # Check if all required steps are completed
        required_steps = [s for s in workflow.steps if s.step_id in ["research", "document_verification", "form_setup"]]
        incomplete_steps = [s for s in required_steps if s.status != ProcessStatus.COMPLETED]
        
        if incomplete_steps:
            return {
                "success": False,
                "error": "Cannot complete application - required steps incomplete",
                "incomplete_steps": [s.step_id for s in incomplete_steps]
            }
        
        # Create automation completion step
        completion_step = WorkflowStep(
            step_id="automation_completion",
            name="Complete Application",
            description="Execute complete automated form filling and submission",
            agent="automation_agent",
            status=ProcessStatus.IN_PROGRESS,
            data={
                "workflow_id": workflow_id,
                "user_inputs": [ui.model_dump() for ui in workflow.user_inputs],
                "confirm_submission": confirm_submission,
                "review_before_submit": review_before_submit
            }
        )
        workflow.steps.append(completion_step)
        
        # Execute automated application
        automation_result = await _execute_complete_automation(workflow, completion_step)
        
        # Update completion step
        completion_step.status = ProcessStatus.COMPLETED if automation_result.get("success") else ProcessStatus.FAILED
        completion_step.result = automation_result
        
        # Update workflow status
        if automation_result.get("success"):
            workflow.status = ProcessStatus.COMPLETED
        else:
            workflow.status = ProcessStatus.FAILED
        
        return {
            "success": automation_result.get("success", False),
            "workflow_id": workflow_id,
            "application_completed": automation_result.get("success", False),
            "automation_result": automation_result,
            "workflow_status": workflow.status,
            "application_reference": automation_result.get("application_reference"),
            "next_steps": automation_result.get("next_steps", [])
        }
        
    except Exception as e:
        logger.error(f"Error completing automated application: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@mcp.tool()
async def pause_workflow(workflow_id: str, reason: str = "User requested") -> Dict[str, Any]:
    """
    Pause an active workflow.
    
    Args:
        workflow_id: Workflow ID to pause
        reason: Reason for pausing
    
    Returns:
        Confirmation of workflow pause
    """
    try:
        workflow = active_workflows.get(workflow_id)
        if not workflow:
            return {"success": False, "error": "Workflow not found"}
        
        workflow.status = ProcessStatus.PAUSED
        logger.info(f"Workflow {workflow_id} paused: {reason}")
        
        return {
            "success": True,
            "workflow_id": workflow_id,
            "status": "paused",
            "reason": reason,
            "message": "Workflow paused successfully"
        }
        
    except Exception as e:
        logger.error(f"Error pausing workflow: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@mcp.tool()
async def resume_workflow(workflow_id: str) -> Dict[str, Any]:
    """
    Resume a paused workflow.
    
    Args:
        workflow_id: Workflow ID to resume
    
    Returns:
        Confirmation of workflow resumption and next steps
    """
    try:
        workflow = active_workflows.get(workflow_id)
        if not workflow:
            return {"success": False, "error": "Workflow not found"}
        
        if workflow.status != ProcessStatus.PAUSED:
            return {"success": False, "error": "Workflow is not paused"}
        
        workflow.status = ProcessStatus.IN_PROGRESS
        next_step = _get_next_pending_step(workflow)
        
        logger.info(f"Workflow {workflow_id} resumed")
        
        return {
            "success": True,
            "workflow_id": workflow_id,
            "status": "resumed",
            "next_step": next_step.model_dump() if next_step else None,
            "message": "Workflow resumed successfully"
        }
        
    except Exception as e:
        logger.error(f"Error resuming workflow: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@mcp.tool()
async def list_active_workflows() -> Dict[str, Any]:
    """
    List all active workflows.
    
    Returns:
        List of active workflows with their status
    """
    try:
        workflows_info = []
        for workflow_id, workflow in active_workflows.items():
            workflows_info.append({
                "workflow_id": workflow_id,
                "title": workflow.title,
                "status": workflow.status,
                "progress": _calculate_workflow_progress(workflow),
                "created_at": workflow.created_at.isoformat() if hasattr(workflow, 'created_at') else None,
                "steps_completed": len([s for s in workflow.steps if s.status == ProcessStatus.COMPLETED]),
                "total_steps": len(workflow.steps)
            })
        
        return {
            "success": True,
            "active_workflows_count": len(workflows_info),
            "workflows": workflows_info
        }
        
    except Exception as e:
        logger.error(f"Error listing workflows: {e}")
        return {
            "success": False,
            "error": str(e)
        }


# Helper functions for workflow management

async def _call_research_agent(tool_name: str, params: Dict[str, Any]) -> Dict[str, Any]:
    """Call research agent tool (simulated)."""
    # In real implementation, this would call the actual research agent MCP server
    # For now, return simulated research result
    if tool_name == "research_government_process":
        return {
            "success": True,
            "process_name": "PAN Card Application",
            "official_website": "https://www.onlineservices.nsdl.com/paam/endUserRegisterContact.html",
            "process_steps": [
                "Fill online application form",
                "Upload documents",
                "Make payment",
                "Submit application",
                "Download acknowledgment"
            ],
            "required_documents": [
                {"type": "identity", "name": "Aadhaar Card", "required": True},
                {"type": "address", "name": "Utility Bill", "required": True},
                {"type": "photo", "name": "Passport Photo", "required": True}
            ],
            "fees": "₹93 + GST",
            "processing_time": "15-20 days",
            "jurisdiction": "India"
        }
    return {"success": False, "error": "Tool not found"}

async def _plan_workflow_steps(workflow: Workflow, research_result: Dict[str, Any], preferred_docs: Optional[List[str]]) -> List[WorkflowStep]:
    """Plan workflow steps based on research results."""
    steps = []
    
    # Document verification step
    doc_step = WorkflowStep(
        step_id="document_verification",
        name="Document Verification",
        description="Verify and prepare required documents",
        agent="coordinator",
        status=ProcessStatus.PENDING,
        data={
            "required_documents": research_result.get("required_documents", []),
            "preferred_documents": preferred_docs or []
        }
    )
    steps.append(doc_step)
    
    # Form setup step
    form_step = WorkflowStep(
        step_id="form_setup",
        name="Form Setup",
        description="Initialize form filling session",
        agent="automation_agent",
        status=ProcessStatus.PENDING,
        data={
            "website_url": research_result.get("official_website"),
            "form_name": research_result.get("process_name")
        }
    )
    steps.append(form_step)
    
    # Form filling step
    fill_step = WorkflowStep(
        step_id="form_filling",
        name="Form Filling",
        description="Fill out the application form",
        agent="automation_agent",
        status=ProcessStatus.PENDING,
        data={"requires_user_input": True}
    )
    steps.append(fill_step)
    
    # Submission step
    submit_step = WorkflowStep(
        step_id="submission",
        name="Form Submission",
        description="Submit the completed application",
        agent="automation_agent",
        status=ProcessStatus.PENDING,
        data={"requires_confirmation": True}
    )
    steps.append(submit_step)
    
    return steps

def _get_next_pending_step(workflow: Workflow) -> Optional[WorkflowStep]:
    """Get the next pending step in the workflow."""
    for step in workflow.steps:
        if step.status == ProcessStatus.PENDING:
            return step
    return None

def _get_current_step(workflow: Workflow) -> Optional[WorkflowStep]:
    """Get the currently in-progress step."""
    for step in workflow.steps:
        if step.status == ProcessStatus.IN_PROGRESS:
            return step
    return None

def _calculate_workflow_progress(workflow: Workflow) -> float:
    """Calculate workflow progress percentage."""
    if not workflow.steps:
        return 0.0
    
    completed = len([s for s in workflow.steps if s.status == ProcessStatus.COMPLETED])
    return (completed / len(workflow.steps)) * 100

def _estimate_workflow_time(workflow: Workflow) -> str:
    """Estimate total workflow completion time."""
    # Simple estimation based on step count
    return f"{len(workflow.steps) * 5}-{len(workflow.steps) * 10} minutes"

def _extract_required_documents(research_result: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Extract required documents from research result."""
    return research_result.get("required_documents", [])

def _step_requires_user_input(step: Optional[WorkflowStep]) -> bool:
    """Check if step requires user input."""
    if not step:
        return False
    return step.data.get("requires_user_input", False)

def _get_required_user_inputs(workflow: Workflow) -> List[str]:
    """Get list of required user inputs for current workflow state."""
    next_step = _get_next_pending_step(workflow)
    if not next_step:
        return []
    
    required_inputs = []
    if next_step.step_id == "document_verification":
        required_inputs.append("document_uploads")
    elif next_step.step_id == "form_filling":
        required_inputs.extend(["personal_information", "contact_details"])
    elif next_step.step_id == "submission":
        required_inputs.append("final_confirmation")
    
    return required_inputs

def _estimate_remaining_time(workflow: Workflow) -> str:
    """Estimate remaining time for workflow completion."""
    remaining_steps = len([s for s in workflow.steps if s.status == ProcessStatus.PENDING])
    return f"{remaining_steps * 3}-{remaining_steps * 7} minutes"

async def _execute_research_step(step: WorkflowStep) -> Dict[str, Any]:
    """Execute a research agent step."""
    # Simulate research agent call
    return {"success": True, "message": "Research step completed"}

async def _execute_automation_step(step: WorkflowStep) -> Dict[str, Any]:
    """Execute an automation agent step."""
    # Simulate automation agent call
    return {"success": True, "message": f"Automation step {step.step_id} completed"}

async def _execute_coordinator_step(step: WorkflowStep) -> Dict[str, Any]:
    """Execute a coordinator step."""
    if step.step_id == "document_verification":
        return {"success": True, "message": "Documents verified successfully"}
    return {"success": True, "message": "Coordinator step completed"}

async def _execute_complete_automation(workflow: Workflow, step: WorkflowStep) -> Dict[str, Any]:
    """Execute complete automation workflow."""
    # This would orchestrate the complete automation process
    return {
        "success": True,
        "application_reference": f"APP{workflow.workflow_id[:8].upper()}",
        "submission_time": datetime.now().isoformat(),
        "next_steps": [
            "Check email for confirmation",
            "Track application status online",
            "Expect processing within 15-20 days"
        ]
    }

async def _validate_document(document_path: str, document_type: str) -> Dict[str, Any]:
    """Validate uploaded document."""
    # Simple validation - check if file exists and has valid extension
    from pathlib import Path
    
    path = Path(document_path)
    if not path.exists():
        return {"valid": False, "error": "File not found"}
    
    valid_extensions = ['.pdf', '.jpg', '.jpeg', '.png']
    if path.suffix.lower() not in valid_extensions:
        return {"valid": False, "error": "Invalid file format"}
    
    return {"valid": True, "file_size": path.stat().st_size}

async def _process_document(document_path: str, document_type: str, document_name: str) -> Dict[str, Any]:
    """Process uploaded document."""
    return {
        "file_path": document_path,
        "document_type": document_type,
        "document_name": document_name,
        "processed_at": datetime.now().isoformat(),
        "status": "ready_for_upload"
    }


def main():
    """Main entry point for the coordinator."""
    logger.info("Starting Form Filling Coordinator MCP Server...")
    
    try:
        # Run the MCP server
        mcp.run(transport="stdio")
    except KeyboardInterrupt:
        logger.info("Shutting down Coordinator...")
    except Exception as e:
        logger.error(f"Error running Coordinator: {e}")
        raise


if __name__ == "__main__":
    main()
