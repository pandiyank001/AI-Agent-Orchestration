from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models import ExecutionRequest, ExecutionResponse
from orchestrator import AgentOrchestrator
import os
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(
    title="AI Agent Orchestrator",
    description="A simple Python agent orchestrator for document processing",
    version="1.0.0"
)

# Initialize orchestrator
orchestrator = AgentOrchestrator()

@app.post("/executeAgentFlow", response_model=ExecutionResponse)
async def execute_agent_flow(
    request: ExecutionRequest,
    db: Session = Depends(get_db)
):
    """
    Execute an agent flow with the provided input data.
    
    - **flow_name**: Name of the flow to execute
    - **input_data**: JSON data to process
    """
    try:
        result = orchestrator.execute_flow(
            flow_name=request.flow_name,
            input_data=request.input_data,
            db=db
        )
        
        if result["status"] == "failed":
            return ExecutionResponse(
                execution_id=result["execution_id"],
                status="failed",
                message="Flow execution failed",
                error=result.get("error")
            )
        else:
            return ExecutionResponse(
                execution_id=result["execution_id"],
                status="completed",
                message="Flow executed successfully",
                result=result
            )
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "AI Agent Orchestrator"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)