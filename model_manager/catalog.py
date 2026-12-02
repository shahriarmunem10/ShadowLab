import json
from dataclasses import dataclass, field, fields
from pathlib import Path

CATALOG_FILE = Path(__file__).resolve().parent / "catalog.json"


@dataclass
class ModelDef:
    id: str
    name: str
    kind: str
    languages: list
    repo: str
    revision: str = "main"
    allow_patterns: list = field(default_factory=list)
    ignore_patterns: list = field(default_factory=list)
    description: str = ""
    license: str = ""
    approx_size_gb: float = 0.0
    vram_gb: float = 0.0
    ram_gb: float = 0.0
    dependencies: str = ""
    python: str = "3.12"
    torch: bool = False
    packages: list = field(default_factory=list)
    no_deps_packages: list = field(default_factory=list)
    requirements_file: str = ""
    worker: str = ""
    supports_cloning: bool = False
    needs_reference: bool = False
    default_voice: str = ""
    params: list = field(default_factory=list)
    notes: str = ""
    env: str = ""
    multilingual: bool = False
    builtin_voices: str = ""
    voice_mode: str = ""
    supports_instruct: bool = False
    speakers: list = field(default_factory=list)

    @property
    def env_key(self):
        return self.env or self.id

    @property
    def language_label(self):
        names = {"en": "English (US)", "bn": "Bangladeshi Bangla"}
        return ", ".join(names.get(x, x) for x in self.languages)


def load_catalog():
    raw = json.loads(CATALOG_FILE.read_text(encoding="utf-8"))
    allowed = {f.name for f in fields(ModelDef)}
    out = {}
    for item in raw["models"]:
        m = ModelDef(**{k: v for k, v in item.items() if k in allowed})
        out[m.id] = m
    return out


def models_for(catalog, kind, language):
    return [m for m in catalog.values() if m.kind == kind and language in m.languages]
