from pydantic import BaseModel
from typing import Any, Dict, List, Optional
from datetime import datetime

class AgentConfig(BaseModel):
    name: str
    type: str
    parameters: Dict[str, Any]

class FlowConfig(BaseModel):
    name: str
    description: str
    agents: List[AgentConfig]

class OrchestrationConfig(BaseModel):
    flows: List[FlowConfig]

class ExecutionRequest(BaseModel):
    flow_name: str
    input_data: Dict[str, Any]

class ExecutionResponse(BaseModel):
    execution_id: str
    status: str
    message: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None