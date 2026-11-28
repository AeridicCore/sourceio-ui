"""Mesh rows → ``$model`` entries and ``$bodygroup`` blocks (pure, no ``bpy``).

``BODYGROUP`` rows sharing a name form one bodygroup of that name; its choices
are the rows in row order, then blank if the group's first row allows it.
"""

import re
from dataclasses import dataclass
from typing import Sequence

from .flex_plan import PlanError

_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]*$')


@dataclass(frozen=True)
class MeshRow:
    """One scanned mesh: ``key`` is the object name; ``name`` the QC name, or
    the bodygroup name for a ``BODYGROUP`` row; ``blank`` its group's blank choice."""
    key: str
    name: str
    role: str
    blank: bool = True

    @property
    def file(self) -> str:
        """Mesh file name: a bodygroup choice's comes from its object, as the
        QC name is shared by the whole group."""
        return default_entry_name(self.key) if self.role == 'BODYGROUP' else self.name


@dataclass(frozen=True)
class Parts:
    """Resolved QC structure: bodygroups are ``(name, choices, blank)``."""
    models: tuple[MeshRow, ...]
    bodygroups: tuple[tuple[str, tuple[MeshRow, ...], bool], ...]


def resolve_parts(rows: Sequence[MeshRow]) -> Parts:
    """Group ``rows`` into model entries and bodygroups; raises :class:`PlanError`."""
    exported = [row for row in rows if row.role != 'SKIP']
    groups: dict[str, list[MeshRow]] = {}
    for row in exported:
        if row.role == 'BODYGROUP':
            groups.setdefault(row.name, []).append(row)

    # QC names: one per $model / eye row and one per bodygroup.
    qc_names = [row.name for row in exported if row.role != 'BODYGROUP'] + list(groups)
    for name in qc_names:
        if not _NAME.match(name):
            raise PlanError(f'{name!r} is not a valid name: use letters, '
                            'digits, "_", "." and "-", starting with a letter '
                            'or digit')
    for name in set(qc_names):
        if qc_names.count(name) > 1:
            raise PlanError(f'Name {name!r} is used twice')
    files: dict[str, str] = {}
    for row in exported:
        if row.file in files:
            raise PlanError(f'{files[row.file]} and {row.key} both export as '
                            f'{row.file!r}: rename one of the objects')
        files[row.file] = row.key

    models = tuple(row for row in exported if row.role == 'MODEL')
    bodygroups = tuple((name, tuple(choices), choices[0].blank)
                       for name, choices in groups.items())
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
