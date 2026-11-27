"""Skills registry discoverable from source and PyInstaller's module archive."""
import importlib
import pkgutil

skill_registry = {}


def load_skills():
    # A frozen package need not have a physical AI/skills directory. pkgutil
    # uses the importer's module catalogue, rather than os.listdir(__file__).
    names={'tasks_core','info_skills'}
    names.update(info.name for info in pkgutil.iter_modules(__path__) if not info.name.startswith('_'))
    for module_name in sorted(names):
        module=importlib.import_module(f'{__name__}.{module_name}')
        skills=getattr(module,'SKILLS',{})
        if not isinstance(skills,dict):raise TypeError('A skill module must expose a dictionary')
        skill_registry.update(skills)


load_skills()
