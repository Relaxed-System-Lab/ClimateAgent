"""
Base class for all agent classes in the climate forecasting/reporting system.
Provides a standard interface for agent execution and enforces a uniform protocol.

Protocol (output dict) must include:
    - protocol_version: str
    - status: 'ok' or 'error'
    - code: (str) generated code (if applicable)
    - code_path: (str) path to code file (if applicable)
    - outputs: (list) list of output files generated (if any)
    - result: (str) main output or report (if any)
    - error: (str) error message (if any)
    - error_type: (str) error class/type (if any)
    - traceback: (str) traceback string (if any)
    - logs: (list) list of log or progress messages (optional)
    - metadata: (dict) additional metadata (optional)
"""
class BaseAgent:
    protocol_version = "1.1"
    def __init__(self, *args, **kwargs):
        self.log_dir = None  # Should be set by each agent to [task_folder]/log

    def run(self, *args, **kwargs):
        """
        Execute the agent's main function. Should be implemented by subclasses.
        Returns:
            dict: Must contain at least the following keys:
                - protocol_version: str
                - status: 'ok' or 'error'
                - code: (str) generated code (if applicable)
                - code_path: (str) path to code file (if applicable)
                - outputs: (list) list of output files generated (if any)
                - result: (str) main output or report (if any)
                - error: (str) error message (if any)
                - error_type: (str) error class/type (if any)
                - traceback: (str) traceback string (if any)
                - logs: (list) list of log or progress messages (optional)
                - metadata: (dict) additional metadata (optional)
        """
        raise NotImplementedError("Subclasses must implement the run() method and return a dict with the uniform protocol.")

    def enforce_protocol(self, result):
        """
        Ensure the result dict conforms to the uniform agent protocol.
        """
        required_keys = [
            "protocol_version", "status", "code", "code_path", "outputs", "result", "error", "error_type", "traceback", "logs", "metadata"
        ]
        result.setdefault("protocol_version", self.protocol_version)
        for key in required_keys:
            if key not in result:
                if key == "logs":
                    result[key] = []
                elif key == "outputs":
                    result[key] = []
                elif key == "metadata":
                    result[key] = {}
                else:
                    result[key] = None
        return result
