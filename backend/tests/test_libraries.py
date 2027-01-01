"""The AI libraries fit together on this computer."""


def test_openclip_can_be_loaded() -> None:
    """It fails when PyTorch and torchvision come from different builds, as once on Linux."""
    import open_clip

    assert "ViT-B-32" in open_clip.list_models()
