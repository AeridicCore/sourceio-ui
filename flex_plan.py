"""Shape-key names → flex controllers and rules (pure, no ``bpy``).

Naming conventions, as used by ReVAmped and Blender Source Tools:

- ``X.L`` / ``X.R``: one stereo controller ``X`` driving both sides.
- ``P1_P2[_...]``: a corrective, every ``_`` part being another shape key of
  the same mesh. It has no controller of its own; its weight is the product of
  its parts' controllers. In a one-sided corrective (``A.L_B``) a sided part
  stands for that side of stereo controller ``A`` (``left_A * B``), so mono
  parts stay mono.
- ``=== ... ===``: a divider key, never exported.

A shape-key name muted on any mesh is skipped on every mesh.
"""

import re
from dataclasses import dataclass
from typing import Sequence

HLMV_FLEX_CONTROLLER_LIMIT = 128
_DIVIDER = re.compile(r'^\s*=+.*=+\s*$')
_SIDES = {'.L': '.R', '.R': '.L'}


class PlanError(ValueError):
    """The scene cannot be turned into a consistent SourceIO setup."""


@dataclass(frozen=True)
class MeshShapes:
    """Shape keys of one mesh: ``(name, muted)`` pairs, Basis excluded."""
    object_name: str
    shapes: tuple[tuple[str, bool], ...]


@dataclass(frozen=True)
class Controller:
    """One SFM slider; a stereo controller becomes ``left_``/``right_``."""
    name: str
    stereo: bool


@dataclass(frozen=True)
class ShapeRule:
    """A shape key driven directly by one controller."""
    object_name: str
    shape: str
    controller: str


@dataclass(frozen=True)
class StereoRule:
    """A ``.L``/``.R`` key pair driven by one stereo controller."""
    object_name: str
    left: str
    right: str
    controller: str


@dataclass(frozen=True)
class CorrectiveRule:
    """A corrective key driven by the product of ``drivers``."""
    object_name: str
    shape: str
    drivers: tuple[str, ...]


@dataclass(frozen=True)
class SidedCorrectiveRule:
    """A one-sided corrective key: product of side-qualified ``factors``.

    ``factors`` name controllers as studiomdl sees them after SourceIO splits
    stereo controllers, e.g. ``('MouthOpen', 'left_MouthGrin')``. Driving it
    through a Stereo rule instead would make SourceIO split the mono parts too.
    """
    object_name: str
    shape: str
    factors: tuple[str, ...]


Rule = ShapeRule | StereoRule | CorrectiveRule | SidedCorrectiveRule


@dataclass(frozen=True)
class FlexPlan:
    """Everything the flex graph needs, plus what the panel reports."""
    controllers: tuple[Controller, ...]
    rules: tuple[Rule, ...]
    skipped_names: frozenset[str]
    to_mute: tuple[tuple[str, str], ...]
    renamed: tuple[tuple[str, str], ...]

    @property
    def slider_count(self) -> int:
        """Sliders shown in SFM (a stereo pair is one slider)."""
        return len(self.controllers)

    @property
    def mdl_count(self) -> int:
        """Flex controllers in the compiled model (stereo counts twice)."""
        return sum(2 if c.stereo else 1 for c in self.controllers)


def identifier(name: str) -> str:
    """Controller name SourceIO accepts: symbols become ``_``."""
    name = re.sub(r'[^A-Za-z0-9_]', '_', name.strip())
    return '_' + name if name and name[0].isdigit() else name


def _side(name: str) -> str:
    return name[-2:] if name[-2:] in _SIDES else ''


def _mirror(name: str) -> str:
    return name[:-2] + _SIDES[name[-2:]]


def plan_flex(meshes: Sequence[MeshShapes]) -> FlexPlan:
    """Plan controllers and rules for ``meshes``; raises :class:`PlanError`."""
    skipped = frozenset(name for mesh in meshes for name, muted in mesh.shapes
                        if muted or _DIVIDER.match(name))
    to_mute = tuple((mesh.object_name, name) for mesh in meshes
                    for name, muted in mesh.shapes
                    if name in skipped and not muted)

    controllers: dict[str, tuple[bool, str]] = {}
    renamed: dict[str, str] = {}

    def controller(source: str, stereo: bool) -> str:
        name = identifier(source)
        known = controllers.get(name)
        if known is None:
            controllers[name] = (stereo, source)
        elif known[0] != stereo:
            raise PlanError(f'{source!r} is a stereo pair on one mesh and a '
                            f'single shape key on another')
        elif known[1] != source:
            raise PlanError(f'Shape keys {known[1]!r} and {source!r} both '
                            f'become flex controller {name!r}; rename one')
        if name != source:
            renamed[source] = name
        return name

    rules: list[Rule] = []
    for mesh in meshes:
        obj = mesh.object_name
        active = [name for name, _ in mesh.shapes if name not in skipped]
        names = set(active)
        correctives = {}
        for name in active:
            parts = name.split('_')
            if (len(parts) > 1 and len(set(parts)) == len(parts)
                    and all(part in names for part in parts)):
                correctives[name] = parts
        base = names - correctives.keys()
        paired = {name for name in base if _side(name) and _mirror(name) in base}

        def factor(part: str) -> str:
            if part in paired:
                prefix = 'left_' if part.endswith('.L') else 'right_'
                return prefix + controller(part[:-2], True)
            return controller(part, False)

        done = set()
        for name in active:
            if name in done:
                continue
            if name in correctives:
                parts = correctives[name]
                if any(part in paired for part in parts):
                    rules.append(SidedCorrectiveRule(obj, name, tuple(map(factor, parts))))
                else:
                    rules.append(CorrectiveRule(obj, name, tuple(map(factor, parts))))
            elif name in paired:
                stem = name[:-2]
                rules.append(StereoRule(obj, stem + '.L', stem + '.R',
                                        controller(stem, True)))
                done.add(_mirror(name))
            else:
                rules.append(ShapeRule(obj, name, controller(name, False)))

    return FlexPlan(
        controllers=tuple(Controller(name, stereo) for name, (stereo, _)
                          in sorted(controllers.items())),
        rules=tuple(rules), skipped_names=skipped, to_mute=to_mute,
        renamed=tuple(renamed.items()))
