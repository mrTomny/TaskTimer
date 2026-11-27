"""Collect original notices offline from the exact build environment. Not a legal certification."""
from __future__ import annotations
import argparse
import hashlib
import importlib.metadata as metadata
import json
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
PROJECT_DOCS = ('LICENSE', 'COPYRIGHT.md', 'THIRD_PARTY_NOTICES.md')
REVIEW_FLAGS = ('dependency_licenses_and_notices', 'native_binary_provenance_and_redistribution',
                'corresponding_source_and_lgpl_requirements', 'assets_and_model_terms',
                'installer_tool_and_release_source_match')


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


def slug(s):
    return re.sub(r'[^a-zA-Z0-9_.-]+', '_', s).strip('.') or 'unknown'


def notice_name(path):
    return (any(part.lower() in ('licenses', 'licences') for part in path.parts[:-1])
            or bool(re.match(r'^(licen[sc]e|copying|copyright|notice|third[-_ ]?party|authors)(?:[._ -]|$)', path.name, re.I)))


def safe_file(path, base):
    return path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(base.resolve())


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def collect(bundle, project=ROOT, distributions=None, base_python=None):
    bundle = bundle.resolve(); project = project.resolve()
    if not (bundle / 'TaskTimer.exe').is_file() or not (bundle / '_internal').is_dir():
        raise ValueError('Expected a fresh TaskTimer onedir bundle')
    # This directory is created by this tool only, in a fresh PyInstaller output.
    dest = bundle / 'licenses'
    if dest.exists():
        raise FileExistsError('licenses already exists; use a fresh bundle, not an installed application')
    dest.mkdir()
    issues = []
    for name in PROJECT_DOCS:
        shutil.copyfile(project / name, bundle / name)
    evidence = project / 'release-compliance'
    packages = []
    review = {}
    review_file = evidence / 'review.json'
    if review_file.is_file():
        review = json.loads(review_file.read_text(encoding='utf-8-sig'))
        if not isinstance(review, dict):
            raise ValueError('review.json must be an object')
    build_only = review.get('build_only_without_notice', {})
    if not isinstance(build_only, dict):
        raise ValueError('build_only_without_notice must be an object')
    for dist in sorted(metadata.distributions() if distributions is None else distributions,
                       key=lambda d: (d.metadata.get('Name', '').lower(), d.version)):
        name = dist.metadata.get('Name') or 'unknown'
        version = dist.version
        ident = slug(name) + '-' + slug(version)
        folder = dest / 'python-packages' / ident
        files = []
        base = Path(dist.locate_file('')).resolve()
        for item in sorted(dist.files or (), key=str):
            rel = Path(str(item))
            if rel.is_absolute() or '..' in rel.parts or not notice_name(rel):
                continue
            source = Path(dist.locate_file(item))
            if not safe_file(source, base):
                continue
            target = folder / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            files.append(str(target.relative_to(dest).as_posix()))
        # Explicit, reviewed supplements for packages whose wheels lack texts.
        manual = evidence / 'notices' / 'python-packages' / ident
        if manual.is_dir():
            for source in sorted(manual.rglob('*')):
                if safe_file(source, manual) and source.suffix.lower() in ('', '.txt', '.md', '.rst', '.html'):
                    target = folder / 'supplement' / source.relative_to(manual)
                    target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(source, target)
                    files.append(target.relative_to(dest).as_posix())
        if not files:
            key = f'{name}=={version}'
            reason = build_only.get(key)
            if not isinstance(reason, str) or not reason.strip():
                issues.append(f'No original notice collected: {name} {version} (may be build-only; review required)')
        packages.append({'name': name, 'version': version,
                         'license_expression': dist.metadata.get('License-Expression'),
                         'license_metadata': dist.metadata.get('License'), 'notice_files': sorted(files)})
    python_root = Path(sys.base_prefix if base_python is None else base_python)
    for filename in ('LICENSE.txt', 'LICENSE', 'LICENSE.md'):
        source = python_root / filename
        if safe_file(source, python_root):
            target = dest / 'Python' / filename
            target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(source, target)
    # Preserve original notices already shipped by PyInstaller and its hooks.
    internal = bundle / '_internal'
    for source in sorted(internal.rglob('*')):
        if safe_file(source, internal) and notice_name(source.relative_to(internal)):
            target = dest / 'bundled-notices' / source.relative_to(internal)
            target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(source, target)
    # Native runtime's own release documentation may be kept next to its DLLs.
    runtime = project / 'runtime'
    if runtime.is_dir():
        for source in sorted(runtime.iterdir()):
            if safe_file(source, runtime) and notice_name(Path(source.name)):
                target = dest / 'runtime-notices' / source.name
                target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(source, target)
    # Only explicit text evidence, not arbitrary local configuration or models.
    manual = evidence / 'notices'
    if manual.is_dir():
        for source in sorted(manual.rglob('*')):
            if not safe_file(source, manual) or source.suffix.lower() not in ('', '.txt', '.md', '.rst', '.html'):
                continue
            if source.relative_to(manual).parts[0] == 'python-packages':
                continue
            target = dest / 'supplement' / source.relative_to(manual)
            target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(source, target)
    if not (dest / 'Python').is_dir() and not (dest / 'supplement' / 'Python').is_dir():
        issues.append('Python original license text missing')
    native = [{'path': p.relative_to(internal).as_posix(), 'sha256': sha(p), 'bytes': p.stat().st_size}
              for p in sorted(internal.rglob('*')) if safe_file(p, internal) and p.suffix.lower() in ('.dll', '.pyd', '.exe')]
    runtime_present = any(x['path'].lower() == 'runtime/llama-server.exe' for x in native)
    if not runtime_present:
        issues.append('Bundled Chrona runtime missing: this is not the full local-inference distribution')
    elif not (dest / 'runtime-notices').is_dir() and not (dest / 'supplement' / 'llama.cpp').is_dir():
        issues.append('Original llama.cpp/native runtime notices missing')
    models = [p.relative_to(bundle).as_posix() for p in bundle.rglob('*') if p.is_file() and p.suffix.lower() == '.gguf']
    if models:
        issues.append('Unexpected bundled GGUF model(s): ' + ', '.join(models))
    source_map = evidence / 'SOURCE_LOCATIONS.md'
    if not source_map.is_file() or not source_map.read_text(encoding='utf-8-sig').strip():
        issues.append('Reviewed corresponding-source locations and LGPL instructions not supplied')
    else:
        shutil.copyfile(source_map, dest / 'SOURCE_LOCATIONS.md')
    shutil.copyfile(project / 'docs' / 'CHRONA_MODELS.md', dest / 'CHRONA_MODELS.md')
    notices = {p.relative_to(dest).as_posix(): sha(p) for p in sorted(dest.rglob('*')) if p.is_file()}
    inventory = {'python_version': sys.version.split()[0], 'packages': packages,
                 'native_binaries': native, 'notice_hashes': notices, 'runtime_present': runtime_present,
                 'models_bundled': models, 'build_only_without_notice': build_only,
                 'project_documents': {n: sha(bundle / n) for n in PROJECT_DOCS}}
    fingerprint = hashlib.sha256(canonical(inventory)).hexdigest()
    if review.get('inventory_sha256') != fingerprint:
        issues.append('No owner review matching this exact dependency/native inventory')
    for flag in REVIEW_FLAGS:
        if review.get(flag) is not True:
            issues.append('Unconfirmed: ' + flag)
    if not isinstance(review.get('reviewed_by'), str) or not review['reviewed_by'].strip():
        issues.append('Reviewer not recorded')
    source_url = review.get('source_url', '')
    # Accept a versioned tag or commit address, not a floating branch or /latest.
    if not isinstance(source_url, str) or not re.fullmatch(r'https://github\.com/mrTomny/TaskTimer/(?:tree/[0-9a-fA-F]{40}|releases/tag/[^\s/?#]+)', source_url) or source_url.endswith('/latest'):
        source_url = ''
        issues.append('Exact corresponding TaskTimer source URL not supplied')
    (bundle / 'SOURCE_CODE.md').write_text(
        '# Corresponding source / Соответствующие исходники\n\n'
        'TaskTimer Python edition: GPL-3.0-only.\n\n'
        + (f'Exact release source (owner-supplied): {source_url}\n\n' if source_url else
           'PENDING: exact corresponding source for this binary has not been recorded. Do not publicly distribute this build yet.\n\n')
        + 'Project: https://github.com/mrTomny/TaskTimer\n\n'
        'See LICENSE and licenses/SOURCE_LOCATIONS.md (when supplied) for dependency source locations and replacement/relinking information. '
        'Source access must remain available without an additional charge.\n', encoding='utf-8')
    result = {'status': 'REVIEW_REQUIRED' if issues else 'OWNER_REVIEW_RECORDED',
              'inventory_sha256': fingerprint, 'issues': issues, 'inventory': inventory,
              'note': 'All installed distributions are inventoried conservatively; this is not proof that each is shipped. '
                      'Human review and matching source availability are required. No network access or legal certification.'}
    # Preserve the exact built executable hash separately; rebuilds can change it.
    result['executable_sha256'] = sha(bundle / 'TaskTimer.exe')
    write_json(dest / 'BUILD_LICENSE_REPORT.json', result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--require-reviewed', action='store_true')
    args = parser.parse_args()
    result = collect(args.bundle)
    write_json(args.report, result)
    print(f"License collection: {result['status']}; {len(result['inventory']['packages'])} installed distributions, "
          f"{len(result['inventory']['native_binaries'])} native files")
    for issue in result['issues']:
        print('REVIEW: ' + issue)
    return 1 if args.require_reviewed and result['issues'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
