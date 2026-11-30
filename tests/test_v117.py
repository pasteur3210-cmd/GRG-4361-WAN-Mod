"""Regression for GUI / batch-manager keyword mismatch reported on Windows."""
import ast
from pathlib import Path

from batch_manager import new_batch, active_batch


def test_gui_new_batch_keyword_matches_api():
    root = Path(__file__).resolve().parents[1]
    tree = ast.parse((root / 'main.py').read_text(encoding='utf-8'))
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
             and isinstance(node.func, ast.Name) and node.func.id == 'new_batch']
    assert calls, 'New Batch GUI call missing'
    api = __import__('inspect').signature(new_batch)
    for call in calls:
        for keyword in call.keywords:
            assert keyword.arg in api.parameters, f'Unsupported new_batch keyword: {keyword.arg}'


def test_gui_keyword_creates_batch(tmp_path):
    records = tmp_path / 'records'
    folder = new_batch(records, '14045678-1', 'Operator1',
                       physical_network_completed=True, expected_count=2, enforce_gate=True)
    assert folder.is_dir()
    assert active_batch(records)[0] == '14045678-1'
