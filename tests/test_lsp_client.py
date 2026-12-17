import pytest

from services.lsp.client import LSPClient


def client_with_text(tmp_path, text):
    client = LSPClient(None, tmp_path)
    path = tmp_path / "example.py"
    client.open_documents[client._uri(path)] = {"text": text}
    return client, path


@pytest.mark.parametrize("line_ending", ["\n", "\r", "\r\n"])
def test_position_preserves_trailing_empty_line(tmp_path, line_ending):
    client, path = client_with_text(tmp_path, f"first{line_ending}")

    assert client._position(path, 2, 1) == {"line": 1, "character": 0}


def test_position_accepts_empty_document_start(tmp_path):
    client, path = client_with_text(tmp_path, "")

    assert client._position(path, 1, 1) == {"line": 0, "character": 0}


def test_position_rejects_character_past_line_end(tmp_path):
    client, path = client_with_text(tmp_path, "abc")

    with pytest.raises(ValueError, match="Character is outside the line"):
        client._position(path, 1, 5)


def test_position_converts_unicode_to_utf16_units(tmp_path):
    client, path = client_with_text(tmp_path, "a😀b")

    assert client._position(path, 1, 3) == {"line": 0, "character": 3}
