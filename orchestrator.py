import json
import uuid
from typing import Dict, Any, List
from datetime import datetime
from sqlalchemy.orm import Session
from database import AgentExecution
from models import OrchestrationConfig, FlowConfig, AgentConfig
from agents import create_agent

class AgentOrchestrator:
    def __init__(self, config_file_path: str = "orchestration_config.json"):
        self.config = self._load_config(config_file_path)
    
    def _load_config(self, config_file_path: str) -> OrchestrationConfig:
        try:
            with open(config_file_path, 'r') as f:
                config_data = json.load(f)
            return OrchestrationConfig(**config_data)
        except FileNotFoundError:
            # Return default config if file doesn't exist
            return self._create_default_config()
    
    def _create_default_config(self) -> OrchestrationConfig:
        return OrchestrationConfig(
            flows=[
                FlowConfig(
                    name="document_processing_flow",
                    description="Extract, validate, and save document data",
                    agents=[
                        AgentConfig(
                            name="document_extractor",
                            type="DocumentExtractionAgent",
                            parameters={
                                "fields_to_extract": ["name", "email", "phone", "address"]
                            }
                        ),
                        AgentConfig(
                            name="data_validator",
                            type="ValidationAgent",
                            parameters={
                                "validation_rules": {
                                    "name": {"required": True, "type": "string"},
                                    "email": {"required": True, "type": "email"},
                                    "phone": {"required": False, "type": "string"},
                                    "address": {"required": False, "type": "string"}
                                }
                            }
                        ),
                        AgentConfig(
                            name="data_creator",
                            type="CreationAgent",
                            parameters={
                                "save_location": "user_database"
                            }
                        )
                    ]
                )
            ]
        )
    
    def execute_flow(self, flow_name: str, input_data: Dict[str, Any], db: Session) -> Dict[str, Any]:
        execution_id = str(uuid.uuid4())
        
        # Create execution record
        execution = AgentExecution(
            execution_id=execution_id,
            flow_name=flow_name,
            status="running",
            input_data=json.dumps(input_data)
        )
        db.add(execution)
        db.commit()
        
        try:
            # Find the flow
            flow = next((f for f in self.config.flows if f.name == flow_name), None)
            if not flow:
                raise ValueError(f"Flow '{flow_name}' not found")
            
            current_data = input_data
            execution_results = []
            
            # Execute agents in sequence
            for agent_config in flow.agents:
                agent = create_agent(agent_config)
                success, result, message = agent.execute(current_data)
                
                execution_results.append({
                    "agent": agent_config.name,
                    "agent_type": agent_config.type,
                    "success": success,
                    "result": result,
                    "message": message
                })
                
                if not success:
                    # Update execution record with error
                    execution.status = "failed"
                    execution.error_message = message
                    execution.completed_at = datetime.now()
                    db.commit()
                    
                    return {
                        "execution_id": execution_id,
                        "status": "failed",
                        "error": message,
                        "results": execution_results
                    }
                
                # Update current_data for next agent
                if agent_config.type == "DocumentExtractionAgent":
                    current_data = result
                    execution.extracted_data = json.dumps(result)
                elif agent_config.type == "ValidationAgent":
                    current_data = result.get("validated_data", current_data)
                    execution.validation_result = json.dumps(result)
                elif agent_config.type == "CreationAgent":
                    current_data = result
                
                db.commit()
            
            # Update execution record with success
            execution.status = "completed"
            execution.final_result = json.dumps(current_data)
            execution.completed_at = datetime.now()
            db.commit()
            
            return {
                "execution_id": execution_id,
                "status": "completed",
                "results": execution_results,
                "final_data": current_data
            }
            
        except Exception as e:
            # Update execution record with error
            execution.status = "failed"
            execution.error_message = str(e)
            execution.completed_at = datetime.now()
            db.commit()
            
            return {
                "execution_id": execution_id,
                "status": "failed",
                "error": str(e)
            }