"""Mesh rows → ``$model`` entries and ``$bodygroup`` blocks (pure, no ``bpy``).

A ``BODYGROUP`` row whose ``switch_to`` is blank owns a bodygroup named after
it, with choices *[itself, blank]*. A row switching to another row joins that
row's bodygroup (following chains to the owner), after the owner and before
the blank choice.
"""

import re
from dataclasses import dataclass
from typing import Sequence

from .flex_plan import PlanError

_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]*$')


@dataclass(frozen=True)
class MeshRow:
    """One scanned mesh: ``key`` is the object name, ``switch_to`` a key or ''."""
    key: str
    name: str
    role: str
    switch_to: str


@dataclass(frozen=True)
class Parts:
    """Resolved QC structure; blank is implied as each bodygroup's last choice."""
    models: tuple[MeshRow, ...]
    bodygroups: tuple[tuple[str, tuple[MeshRow, ...]], ...]


def resolve_parts(rows: Sequence[MeshRow]) -> Parts:
    """Group ``rows`` into model entries and bodygroups; raises :class:`PlanError`."""
    by_key = {row.key: row for row in rows}

    def owner(row: MeshRow) -> MeshRow:
        seen = [row.key]
        while row.switch_to:
            target = by_key.get(row.switch_to)
            if target is None or target.role != 'BODYGROUP':
                state = 'missing' if target is None else target.role
                raise PlanError(f'{row.name!r} switches to {row.switch_to!r}, '
                                f'which is {state}, not a bodygroup')
            if target.key in seen:
                raise PlanError(f'Bodygroup switch loop: {" -> ".join(seen)}')
            seen.append(target.key)
            row = target
        return row

    models = tuple(row for row in rows if row.role == 'MODEL')
    groups: dict[str, list[MeshRow]] = {}
    for row in rows:
        if row.role == 'BODYGROUP':
            groups.setdefault(owner(row).key, [])
    for row in rows:
        if row.role == 'BODYGROUP':
            choices = groups[owner(row).key]
            if row.key == owner(row).key:
                choices.insert(0, row)
            else:
                choices.append(row)
    bodygroups = tuple((by_key[key].name, tuple(choices))
                       for key, choices in groups.items())

    # Every exported row's name is a QC name or a mesh file name (or both).
    seen: set[str] = set()
    for name in [row.name for row in rows if row.role != 'SKIP']:
        if not _NAME.match(name):
            raise PlanError(f'{name!r} is not a valid name: use letters, '
                            'digits, "_", "." and "-", starting with a letter '
                            'or digit')
        if name in seen:
            raise PlanError(f'Name {name!r} is used twice')
        seen.add(name)
    return Parts(models, bodygroups)


def default_entry_name(object_name: str) -> str:
    """Short QC name for an object: ``ReVAmped_head_Loona.001`` → ``head_loona``."""
    name = re.sub(r'\.\d{3}$', '', object_name)
    name = re.sub(r'(?i)^revamped_', '', name)
    return re.sub(r'[^A-Za-z0-9_.-]', '_', name).lower()


def _join(material_dir: str, stem: str, extension: str) -> str:
    folder = material_dir.replace('\\', '/').strip('/')
    return f'{folder}/{stem}{extension}' if folder else f'{stem}{extension}'


def vmt_path(material_dir: str, material_name: str) -> str:
    """VMT path under ``materials/`` named after the Blender material."""
    return _join(material_dir, material_name, '.vmt')


def vtf_path(material_dir: str, material_name: str, suffix: str = '') -> str:
    """VTF path under ``materials/``: ``<dir>/<material><suffix>.vtf``."""
    return _join(material_dir, material_name + suffix, '.vtf')
