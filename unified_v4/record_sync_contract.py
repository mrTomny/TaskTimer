"""Tested conflict decisions for future record sync; no transport or DB writes.

The active Supabase integration remains whole-database backup. This module
specifies when a future CAS endpoint may push/pull or must retain a conflict.
"""
from copy import deepcopy
from dataclasses import dataclass


@dataclass(frozen=True)
class SyncRecord:
    owner_id: str
    record_id: str
    version: int
    payload: dict
    deleted: bool = False

    def __post_init__(self):
        if not self.owner_id or not self.record_id or type(self.version) is not int or self.version<0:
            raise ValueError('Invalid record identity/version')
        if not isinstance(self.payload,dict) or type(self.deleted) is not bool:
            raise ValueError('Invalid record snapshot')


@dataclass(frozen=True)
class SyncDecision:
    action: str
    expected_version: int | None
    local: SyncRecord | None
    remote: SyncRecord | None


def decide_record_sync(local,remote,*,dirty=False):
    """None remote is an authenticated NOT FOUND, never a network failure.

    Versions refer to the last acknowledged server revision. Dirty content
    keeps that base revision until a successful compare-and-swap commit.
    No clocks or last-write-wins rules discard concurrent user input.
    """
    if local is not None and remote is not None:
        if (local.owner_id,local.record_id)!=(remote.owner_id,remote.record_id):
            raise ValueError('Cross-account/record comparison refused')
    if dirty and local is None:raise ValueError('Deletion requires an explicit tombstone')
    action='noop';expected=None
    if local is None and remote is not None:action='pull'
    elif local is not None and remote is None:
        if dirty and local.version==0:action='push';expected=0
        else:action='conflict'  # No implicit physical deletion or server reset.
    elif local is not None:
        same=local.payload==remote.payload and local.deleted==remote.deleted
        if remote.version<local.version:action='conflict'
        elif same:action='ack'
        elif not dirty and remote.version>local.version:action='pull'
        elif dirty and remote.version==local.version:action='push';expected=remote.version
        else:action='conflict'
    return SyncDecision(action,expected,deepcopy(local),deepcopy(remote))
