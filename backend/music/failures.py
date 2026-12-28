"""Only stable codes cross the process boundary. Never include prompts or raw stderr."""
from dataclasses import dataclass


@dataclass
class EngineFailure(Exception):
    code: str
    stage: str
    exit_code: int

    @property
    def transient(self):
        return self.code in {"timeout", "connection", "memory", "stream", "server_busy"}

    def message(self):
        hint = {
            "low_memory": "RAM dan swap hampir habis. Kosongkan memori / Low RAM and swap. Free memory",
            "killed": "Proses dihentikan. Periksa log sistem / Process killed. Check system logs",
            "memory": "Kosongkan RAM / Free memory",
            "setup": "Cek instalasi Flash / Check Flash installation",
            "disk": "Cek ruang disk / Check disk space",
            "invalid": "Periksa pengaturan / Check settings",
        }.get(self.code, "Coba pratinjau 5 dtk / Try a 5 s preview")
        return f"ACE · {self.stage} · {self.code} · exit {self.exit_code} · {hint}"
