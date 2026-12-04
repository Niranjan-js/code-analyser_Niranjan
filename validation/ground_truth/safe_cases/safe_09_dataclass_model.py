from dataclasses import dataclass

@dataclass(frozen=True)
class Config:
    timeout: int = 30
    retries: int = 3
