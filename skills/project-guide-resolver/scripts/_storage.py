from __future__ import annotations

import errno
import hashlib
import os
import secrets
import stat
from contextlib import suppress
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from _assignment import snapshot_assignment
from _common import CliFailure, canonical_json, sha256_identity
from _models import ArtifactView, AssignmentInput, AssignmentSnapshot, ProjectGuide

BOOTSTRAP_NAME = ".bootstrap"
GUIDE_NAME = "project-guide.json"


@dataclass(frozen=True)
class ArtifactInspection:
    view: ArtifactView
    content: bytes | None = None


class ArtifactPathKind(StrEnum):
    ABSENT = "absent"
    INVALID_BOOTSTRAP = "invalid_bootstrap"
    INVALID_GUIDE = "invalid_guide"
    REGULAR = "regular"


def guide_path(assignment: AssignmentSnapshot) -> Path:
    return assignment.source.project_root / BOOTSTRAP_NAME / GUIDE_NAME


def invalid_path_view(assignment: AssignmentSnapshot, message: str) -> ArtifactInspection:
    identity = sha256_identity({"diagnostic": message, "path": guide_path(assignment).as_posix()})
    return ArtifactInspection(
        ArtifactView(
            classification="invalid",
            identity=identity,
            path=guide_path(assignment),
            diagnostics=(message,),
        )
    )


def directory_flags() -> int:
    nofollow = getattr(os, "O_NOFOLLOW", None)
    directory = getattr(os, "O_DIRECTORY", None)
    if nofollow is None or directory is None:
        raise RuntimeError("safe Project Guide publication requires O_NOFOLLOW and O_DIRECTORY")
    return os.O_RDONLY | nofollow | directory


def read_regular_guide(project_root: Path) -> bytes:
    root_descriptor = os.open(project_root, directory_flags())
    try:
        bootstrap_descriptor = os.open(
            BOOTSTRAP_NAME,
            directory_flags(),
            dir_fd=root_descriptor,
        )
        try:
            guide_descriptor = os.open(
                GUIDE_NAME,
                os.O_RDONLY | os.O_NOFOLLOW,
                dir_fd=bootstrap_descriptor,
            )
            try:
                if not stat.S_ISREG(os.fstat(guide_descriptor).st_mode):
                    raise OSError(errno.EINVAL, "Project Guide is not a regular file")
                with os.fdopen(guide_descriptor, "rb") as guide_file:
                    guide_descriptor = -1
                    return guide_file.read()
            finally:
                if guide_descriptor >= 0:
                    os.close(guide_descriptor)
        finally:
            os.close(bootstrap_descriptor)
    finally:
        os.close(root_descriptor)


def classify_artifact_path(assignment: AssignmentSnapshot) -> ArtifactPathKind:
    bootstrap = assignment.source.project_root / BOOTSTRAP_NAME
    try:
        bootstrap_status = bootstrap.lstat()
    except FileNotFoundError:
        return ArtifactPathKind.ABSENT
    if not stat.S_ISDIR(bootstrap_status.st_mode) or stat.S_ISLNK(bootstrap_status.st_mode):
        return ArtifactPathKind.INVALID_BOOTSTRAP

    target = guide_path(assignment)
    try:
        target_status = target.lstat()
    except FileNotFoundError:
        return ArtifactPathKind.ABSENT
    if not stat.S_ISREG(target_status.st_mode) or stat.S_ISLNK(target_status.st_mode):
        return ArtifactPathKind.INVALID_GUIDE
    return ArtifactPathKind.REGULAR


def inspect_artifact(assignment: AssignmentSnapshot) -> ArtifactInspection:
    path_kind = classify_artifact_path(assignment)
    if path_kind is ArtifactPathKind.ABSENT:
        return ArtifactInspection(ArtifactView("absent", "absent", guide_path(assignment)))
    if path_kind is ArtifactPathKind.INVALID_BOOTSTRAP:
        return invalid_path_view(assignment, ".bootstrap must be a real project directory")
    if path_kind is ArtifactPathKind.INVALID_GUIDE:
        return invalid_path_view(assignment, "Project Guide path must be a regular file")
    try:
        content = read_regular_guide(assignment.source.project_root)
    except OSError as error:
        raise CliFailure(
            "assignment_read_failure", f"guide cannot be read safely: {error}", 3
        ) from error
    identity = f"sha256:{hashlib.sha256(content).hexdigest()}"
    return ArtifactInspection(ArtifactView("existing", identity, guide_path(assignment)), content)


def artifact_path_is_absent(assignment: AssignmentSnapshot) -> bool:
    return classify_artifact_path(assignment) is ArtifactPathKind.ABSENT


def open_temporary(bootstrap_descriptor: int) -> tuple[int, str]:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    for _ in range(8):
        name = f".project-guide.{secrets.token_hex(16)}.tmp"
        try:
            return os.open(name, flags, 0o600, dir_fd=bootstrap_descriptor), name
        except FileExistsError:
            continue
    raise RuntimeError("cannot allocate a unique Project Guide temporary file")


def open_bootstrap(project_root: Path) -> tuple[int, int, bool]:
    root_descriptor = os.open(project_root, directory_flags())
    created = False
    try:
        try:
            os.mkdir(BOOTSTRAP_NAME, mode=0o755, dir_fd=root_descriptor)
            created = True
            os.fsync(root_descriptor)
        except FileExistsError:
            pass
        try:
            bootstrap_descriptor = os.open(
                BOOTSTRAP_NAME,
                directory_flags(),
                dir_fd=root_descriptor,
            )
        except OSError as error:
            raise CliFailure(
                "artifact_conflict",
                ".bootstrap is not a safe project directory",
                4,
            ) from error
    except Exception:
        os.close(root_descriptor)
        raise
    return root_descriptor, bootstrap_descriptor, created


def cleanup_created_bootstrap(root_descriptor: int, created: bool) -> None:
    if not created:
        return
    with suppress(OSError):
        os.rmdir(BOOTSTRAP_NAME, dir_fd=root_descriptor)
        os.fsync(root_descriptor)


def publish_no_replace(
    source: AssignmentInput,
    expected_manifest_identity: str,
    guide: ProjectGuide,
) -> AssignmentSnapshot:
    root_descriptor, bootstrap_descriptor, created = open_bootstrap(source.project_root)
    temporary_name: str | None = None
    published = False
    try:
        temporary_descriptor, temporary_name = open_temporary(bootstrap_descriptor)
        with os.fdopen(temporary_descriptor, "wb") as temporary_file:
            temporary_file.write(canonical_json(guide.to_json()))
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        fresh_assignment = snapshot_assignment(source)
        if fresh_assignment.manifest.identity() != expected_manifest_identity:
            raise CliFailure(
                "stale_assignment",
                "Assignment evidence changed after inspection",
                4,
            )
        try:
            os.link(
                temporary_name,
                GUIDE_NAME,
                src_dir_fd=bootstrap_descriptor,
                dst_dir_fd=bootstrap_descriptor,
                follow_symlinks=False,
            )
        except FileExistsError as error:
            raise CliFailure(
                "artifact_conflict",
                "Project Guide appeared after inspection",
                4,
            ) from error
        published = True
        os.fsync(bootstrap_descriptor)
        return fresh_assignment
    finally:
        if temporary_name is not None:
            with suppress(OSError):
                os.unlink(temporary_name, dir_fd=bootstrap_descriptor)
        os.close(bootstrap_descriptor)
        if not published:
            cleanup_created_bootstrap(root_descriptor, created)
        os.close(root_descriptor)
