"""Smart-mode model request accounting and preflight budgets; no secret persistence."""
from __future__ import annotations
import os

class BudgetExceeded(RuntimeError): pass

def env_limit(name,default,minimum,maximum):
    try: v=int(os.getenv(name,str(default)))
    except ValueError as e: raise ValueError(name+" must be an integer") from e
    if not minimum<=v<=maximum: raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return v

class Budget:
    def __init__(self):
        self.input_limit=env_limit("WATCHBUG_INPUT_BUDGET",80000,1000,500000)
        self.output_limit=env_limit("WATCHBUG_OUTPUT_BUDGET",16000,1000,64000)
        self.round_limit=env_limit("WATCHBUG_MAX_ROUNDS",10,1,16)
        self.input=0;self.output=0;self.cache_read=0;self.cache_write=0
        self.model_requests=0;self.count_requests=0;self.estimated_input=0

    def create(self,client,model,system,tools,messages,create):
        if self.model_requests>=self.round_limit: raise BudgetExceeded("Model request limit reached.")
        remaining=self.output_limit-self.output
        if remaining<256: raise BudgetExceeded("Remaining output budget is too low.")
        # Count call uses the already-approved evidence and same tools. No model generation.
        counted=client.messages.count_tokens(model=model,system=system,tools=tools,messages=messages)
        self.count_requests+=1
        n=getattr(counted,"input_tokens",None)
        if type(n) is not int or n<0: raise RuntimeError("Token count unavailable; stopped before model generation.")
        if self.input+self.cache_read+self.cache_write+n>self.input_limit:
            raise BudgetExceeded("Estimated cumulative input budget would be exceeded.")
        self.estimated_input+=n
        self.model_requests+=1
        response=create(client.messages.create,model=model,max_tokens=min(4096,remaining),
                        system=system,tools=tools,messages=messages)
        usage=response.usage
        self.input+=usage.input_tokens;self.output+=usage.output_tokens
        self.cache_read+=getattr(usage,"cache_read_input_tokens",0) or 0
        self.cache_write+=getattr(usage,"cache_creation_input_tokens",0) or 0
        # Preflight is an estimate; stop if actual usage exceeds configured budget.
        if self.input+self.cache_read+self.cache_write>self.input_limit or self.output>self.output_limit:
            raise BudgetExceeded("Actual token budget exceeded; no candidate saved.")
        return response

    def metrics(self):
        return {"model_requests":self.model_requests,"count_requests":self.count_requests,
                "input_tokens":self.input,"output_tokens":self.output,
                "cache_read_input_tokens":self.cache_read,"cache_creation_input_tokens":self.cache_write,
                "estimated_input_tokens":self.estimated_input,"input_budget":self.input_limit,
                "output_budget":self.output_limit,"round_budget":self.round_limit,
                "cost_usd":None}
