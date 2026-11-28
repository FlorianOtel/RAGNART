"""
The client card template under example/client/ must stay in step with the card loader.

client.yaml.example is the template an operator copies to ~/.ragnart/client.yaml on a host. It must pass
load_client_card() with the loader's current rules, so a copy with its placeholders filled in is never refused for
a key the template forgot. The loader refuses a card that is readable by its group or by others, and a git checkout
gives the template the default mode (0644), so the test loads a copy made in tmp_path and set to 0600, as the
operator's copy would be.
"""

import os
import shutil
import stat
from pathlib import Path

from ragnart.client_card import load_client_card

REPO_ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_CLIENT = REPO_ROOT / "example" / "client"


def _private_copy_of_template(tmp_path: Path) -> Path:
    copy = tmp_path / "client.yaml"
    shutil.copyfile(EXAMPLE_CLIENT / "client.yaml.example", copy)
    os.chmod(copy, stat.S_IRUSR | stat.S_IWUSR)
    return copy


def test_client_template_loads_with_the_card_loader(tmp_path):
    # load_client_card() raises ClientCardError naming the problem when the card is malformed or not private.
    card = load_client_card(str(_private_copy_of_template(tmp_path)))

    # Two placeholder registrars, in the template's order.
    assert list(card) == ["your-registrar-one", "your-registrar-two"]
    for entry in card.values():
        assert set(entry) == {"url", "secret_file"}


def test_client_template_holds_only_placeholders(tmp_path):
    card = load_client_card(str(_private_copy_of_template(tmp_path)))

    # Every name stays a placeholder, every URL is on the reserved example domain, and every secret file
    # sits under the conventional ~/.ragnart/secrets/ folder, so nothing in the template is a real deployment value.
    for name, entry in card.items():
        assert name.startswith("your-")
        assert entry["url"].startswith("http://") and entry["url"].endswith(".example.invalid:8100")
        assert entry["secret_file"].endswith(f"/.ragnart/secrets/{name}")
        assert "/.ragnart/secrets/" in entry["secret_file"]
