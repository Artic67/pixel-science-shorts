import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("PYTHONUTF8", "1")

import pytest  # noqa: E402


@pytest.fixture(scope="session")
def pal():
    from psl.palette import Palette
    return Palette()


def tiny_film():
    """Three short scenes with voice lines; used by the pipeline tests (durations are estimated, no TTS)."""
    from psl import spec
    return {"format": spec.FORMAT, "title": "TEST?", "slug": "test", "seed": 3, "audio": {"mood": "wonder", "seed": 1},
            "beats": {"open_loops": ["v1", "v2", "v3"], "surprise": "v2", "loop_back": "v3"},
            "scenes": [
                {"id": "s1", "archetype": "harbor_skyline", "params": {"subject": "clock"}, "camera": {"setup": "wide_push"},
                 "voice": [{"id": "v1", "text": "Would a clock keep time?", "caption": "WOULD A *CLOCK* KEEP TIME?"}]},
                {"id": "s2", "archetype": "interior_floor", "transition": "dither", "camera": {"setup": "wide_push"},
                 "annotations": [{"type": "counter", "anchor": "bob", "value": "period_s", "fmt": "{v:.1f} S", "fact": "f1",
                                  "t": ["v2@2 seconds", "end"], "cue": "v2@2 seconds", "dx": 30, "dy": -40}],
                 "voice": [{"id": "v2", "text": "One swing takes 2 seconds here.", "caption": "ONE SWING: *2 SECONDS*"}]},
                {"id": "s3", "archetype": "harbor_skyline", "params": {"subject": "clock"}, "transition": "whip", "camera": {"setup": "pan_right"},
                 "voice": [{"id": "v3", "text": "So the clock keeps time.", "caption": "THE *CLOCK* KEEPS TIME"}]},
            ]}


def tiny_facts():
    return {"claim": "A test claim.", "facts": [
        {"id": "f1", "statement": "Period of a 1 m pendulum", "value": 2.006, "unit": "s", "type": "computed", "display": ["2", "2.0"],
         "from": ["f2", "f3"], "check": {"expr": "2*pi*sqrt(f2/f3)", "tol": 0.01}},
        {"id": "f2", "statement": "Length", "value": 1.0, "unit": "m", "type": "chosen", "display": ["1"], "note": "round"},
        {"id": "f3", "statement": "Gravity", "value": 9.81, "unit": "m/s^2", "type": "defined", "display": ["9.81"],
         "source": "https://www.bipm.org/en/publications/si-brochure"}]}
