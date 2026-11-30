"""Resource lookup independent of UI host, for source and frozen V4."""
from .runtime import resource_root

def get_resource_path(relative_path):
    return str(resource_root() / relative_path)
