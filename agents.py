import json
import os
from typing import Dict, Any, Tuple
from datetime import datetime
from openai import AzureOpenAI
from dotenv import load_dotenv
from models import AgentConfig

load_dotenv()

class BaseAgent:
    def __init__(self, name: str, parameters: Dict[str, Any]):
        self.name = name
        self.parameters = parameters

    def execute(self, input_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any], str]:
        raise NotImplementedError

class DocumentExtractionAgent(BaseAgent):
    def __init__(self, name: str, parameters: Dict[str, Any]):
        super().__init__(name, parameters)
        self.client = AzureOpenAI(
            api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT")
        )

    def execute(self, input_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any], str]:
        try:
            # Extract fields to extract from parameters
            fields_to_extract = self.parameters.get("fields_to_extract", [])
            
            # Use Azure OpenAI to extract data
            prompt = f"""
            Extract the following fields from the given JSON data: {fields_to_extract}
            
            Input data: {json.dumps(input_data)}
            
            Return the extracted data as a JSON object with only the requested fields.
            If a field is not found, set its value to null.
            """
            
            response = self.client.chat.completions.create(
                model=os.getenv("AZURE_OPENAI_MODEL"),
                messages=[{"role": "user", "content": prompt}],
                temperature=float(os.getenv("AZURE_OPENAI_TEMPERATURE", 0.0))
            )
            
            extracted_content = response.choices[0].message.content
            
            # Try to parse as JSON
            try:
                extracted_data = json.loads(extracted_content)
            except json.JSONDecodeError:
                # Fallback: extract fields directly from input
                extracted_data = {field: input_data.get(field) for field in fields_to_extract}
            
            return True, extracted_data, "Data extraction completed successfully"
            
        except Exception as e:
            return False, {}, f"Extraction failed: {str(e)}"

class ValidationAgent(BaseAgent):
    def execute(self, input_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any], str]:
        try:
            validation_rules = self.parameters.get("validation_rules", {})
            validation_results = {}
            all_valid = True
            
            for field, rules in validation_rules.items():
                field_value = input_data.get(field)
                field_valid = True
                field_errors = []
                
                # Required field validation
                if rules.get("required", False) and (field_value is None or field_value == ""):
                    field_valid = False
                    field_errors.append(f"{field} is required")
                
                # Type validation
                expected_type = rules.get("type")
                if expected_type and field_value is not None:
                    if expected_type == "string" and not isinstance(field_value, str):
                        field_valid = False
                        field_errors.append(f"{field} must be a string")
                    elif expected_type == "number" and not isinstance(field_value, (int, float)):
                        field_valid = False
                        field_errors.append(f"{field} must be a number")
                    elif expected_type == "email" and isinstance(field_value, str):
                        if "@" not in field_value or "." not in field_value:
                            field_valid = False
                            field_errors.append(f"{field} must be a valid email")
                
                validation_results[field] = {
                    "valid": field_valid,
                    "errors": field_errors
                }
                
                if not field_valid:
                    all_valid = False
            
            result = {
                "overall_valid": all_valid,
                "field_validations": validation_results,
                "validated_data": input_data if all_valid else {}
            }
            
            message = "Validation passed" if all_valid else "Validation failed"
            return all_valid, result, message
            
        except Exception as e:
            return False, {}, f"Validation failed: {str(e)}"

class CreationAgent(BaseAgent):
    def execute(self, input_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any], str]:
        try:
            # Mock save operation
            save_location = self.parameters.get("save_location", "default_storage")
            
            # Simulate saving data
            saved_record = {
                "id": f"record_{hash(str(input_data)) % 10000}",
                "data": input_data,
                "saved_to": save_location,
                "saved_at": str(datetime.now()),
                "status": "saved"
            }
            
            return True, saved_record, f"Data saved successfully to {save_location}"
            
        except Exception as e:
            return False, {}, f"Creation failed: {str(e)}"

# Agent factory
def create_agent(agent_config: AgentConfig) -> BaseAgent:
    agent_map = {
        "DocumentExtractionAgent": DocumentExtractionAgent,
        "ValidationAgent": ValidationAgent,
        "CreationAgent": CreationAgent
    }
    
    agent_class = agent_map.get(agent_config.type)
    if not agent_class:
        raise ValueError(f"Unknown agent type: {agent_config.type}")
    
    return agent_class(agent_config.name, agent_config.parameters)