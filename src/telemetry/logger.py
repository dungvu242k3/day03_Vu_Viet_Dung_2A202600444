import logging
import json
import os
from datetime import datetime
from typing import Any, Dict

class IndustryLogger:
    """
    Structured logger that simulates industry practices.
    Outputs:
    1. console: Human-readable trace (ReAct style)
    2. logs/*.log: Structured JSON records
    3. logs/trace_*.txt: Human-readable ReAct-style trace records
    """
    def __init__(self, name: str = "AI-Lab-Agent", log_dir: str = "logs"):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.INFO)
        self.log_dir = log_dir
        
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)

        # Clear existing handlers to avoid double logging
        if self.logger.handlers:
            self.logger.handlers.clear()

        # Date for filenames
        date_str = datetime.now().strftime('%Y-%m-%d')
        
        # 1. Main JSON Log File
        self.log_file = os.path.join(log_dir, f"{date_str}.log")
        file_handler = logging.FileHandler(self.log_file, encoding='utf-8')
        # Use simple format for JSON lines
        file_handler.setFormatter(logging.Formatter('%(message)s'))
        self.logger.addHandler(file_handler)
        
        # 2. Human-Readable Trace File (for easy reading without JSON parsing)
        self.trace_file = os.path.join(log_dir, f"trace_{date_str}.txt")
        
        # 3. Console Handler
        console_handler = logging.StreamHandler()
        self.logger.addHandler(console_handler)

    def _write_to_trace(self, text: str):
        """Helper to append human-readable text to the trace file."""
        try:
            with open(self.trace_file, "a", encoding="utf-8") as f:
                f.write(text + "\n")
        except Exception as e:
            print(f"Error writing to trace file: {e}")

    def log_event(self, event_type: str, data: Dict[str, Any]):
        """Logs a generic event with a timestamp and type."""
        payload = {
            "timestamp": datetime.utcnow().isoformat(),
            "event": event_type,
            "data": data
        }
        json_payload = json.dumps(payload, ensure_ascii=False)
        self.logger.info(json_payload)
        
        # Also add to trace file for context
        self._write_to_trace(f"[{payload['timestamp']}] EVENT: {event_type} | DATA: {json.dumps(data, ensure_ascii=False)}")

    def log_step(self, step_number: str, thought: str, action: str = None, observation: str = None, error: str = None):
        """
        Logs an agent step in ReAct format (Thought, Action, Observation).
        """
        timestamp = datetime.utcnow().isoformat()
        
        # 1. Prepare JSON Payload
        payload = {
            "timestamp": timestamp,
            "event": f"STEP_{step_number}",
            "thought": thought,
            "action": action,
            "observation": observation,
            "error": error
        }
        json_payload = json.dumps(payload, ensure_ascii=False)
        
        # 2. Prepare Human-Readable format
        header = f"\n{'='*25} [STEP {step_number} @ {timestamp}] {'='*25}"
        body = f"\n🧠 THOUGHT: {thought}"
        if action:
            body += f"\n🛠️  ACTION: {action}"
        if observation:
            # We save full observation to file, but truncate for console in log() if we wanted
            body += f"\n👁️  OBSERVATION: {observation}"
        if error:
            body += f"\n❌ ERROR: {error}"
        footer = f"\n{'='*80}"
        
        # Full content for files
        full_trace = f"{header}{body}{footer}"
        
        # 3. Log to Console (using a slightly shorter version for readability)
        console_obs = (observation[:500] + "...") if observation and len(observation) > 500 else observation
        console_body = f"\n🧠 THOUGHT: {thought}"
        if action: console_body += f"\n🛠️  ACTION: {action}"
        if observation: console_body += f"\n👁️  OBSERVATION: {console_obs}"
        if error: console_body += f"\n❌ ERROR: {error}"
        
        print(f"{header}{console_body}{footer}")
        
        # 4. Save to files
        self.logger.info(json_payload) # Goes to .log JSON file
        self._write_to_trace(full_trace) # Goes to .txt trace file

    def info(self, msg: str):
        self.logger.info(msg)
        self._write_to_trace(f"INFO: {msg}")

    def error(self, msg: str, exc_info=True):
        self.logger.error(msg, exc_info=exc_info)
        self._write_to_trace(f"ERROR: {msg}")

# Global logger instance
logger = IndustryLogger()
