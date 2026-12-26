"""Members configured for the GPU dashboard and usage ranking."""

from config import MEMBER_GROUPS

MEMBERS = tuple(member for group in MEMBER_GROUPS for member in group['members'])
MEMBER_USERNAMES = frozenset(member['username'] for member in MEMBERS)
