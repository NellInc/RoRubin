"""Replay a short action prefix in a cooperating engine. For trusted games only."""

import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


class Engine:
    def __init__(self, kind, binary, project, script="res://signal.gd"):
        root = Path(project).resolve()
        exe = Path(binary).resolve()
        if kind == "godot":
            self.cmd = [
                exe,
                "--headless",
                "--audio-driver",
                "Dummy",
                "--path",
                root,
                "--script",
                script,
                "--quit-after",
                "600",
            ]
        elif kind == "renpy":
            self.cmd = [exe, root, "run"]
        else:
            raise ValueError(kind)

    def reset(self, seed):
        self.seed = seed
        self.moves = []
        self._run()

    def _run(self):
        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work / "input.json").write_text(json.dumps(self.moves))
            env = dict(
                PATH=os.environ["PATH"],
                HOME=tmp,
                TMPDIR=tmp,
                RORUBIN_SESSION=tmp,
                RORUBIN_SEED=str(self.seed),
                SDL_VIDEODRIVER="dummy",
                SDL_AUDIODRIVER="dummy",
                RENPY_DISABLE_SOUND="1",
                RENPY_RENDERER="sw",
                RENPY_DISABLE_JOYSTICK="1",
                RENPY_SAVE_DIRECTORY=tmp,
                RENPY_PERFORMANCE_TEST="0",
            )
            subprocess.run(self.cmd, cwd=work, env=env, check=True)
            self.state = json.loads((work / "state.json").read_text())

    def observe(self):
        return self.state

    def act(self, key):
        if key not in self.state["actions"]:
            raise ValueError(key)
        self.moves.append(key)
        self._run()
