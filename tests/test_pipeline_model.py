"""
Tests for the pipeline-to-model declaration in ragnart/schema.py: PIPELINE_MODELS, the picture-description
model pinned for p2, and check_pipeline_model(). A configuration naming any embedding model other than the one
the current pipeline was built with is refused. A configuration may name only server_url under image_description.
"""

from __future__ import annotations

import pytest

from ragnart.schema import (
    CURRENT_PIPELINE_VERSION,
    PICTURE_DESCRIPTION_MODEL,
    PIPELINE_DESCRIPTION_MODELS,
    PIPELINE_MODELS,
    PIPELINE_VERSION_P1,
    PIPELINE_VERSION_P2,
    PIPELINE_VERSION_P3,
    PipelineModelError,
    check_pipeline_model,
)


def _config_naming(model: str) -> dict:
    """The smallest configuration shape check_pipeline_model() reads: rag.embedding_model."""
    return {"rag": {"embedding_model": model}}


def test_p1_p2_and_p3_are_declared_to_use_bge_m3():
    assert PIPELINE_MODELS == {
        PIPELINE_VERSION_P1: "bge-m3", PIPELINE_VERSION_P2: "bge-m3", PIPELINE_VERSION_P3: "bge-m3",
    }


def test_p3_is_the_current_pipeline_and_p2_pins_the_description_model():
    assert CURRENT_PIPELINE_VERSION == PIPELINE_VERSION_P3 == "p3"
    assert PIPELINE_DESCRIPTION_MODELS == {PIPELINE_VERSION_P2: "granite-vision-5.0:4b-q4km"}
    assert PICTURE_DESCRIPTION_MODEL == "granite-vision-5.0:4b-q4km"


def test_configuration_with_only_the_server_url_under_image_description_passes():
    check_pipeline_model({"rag": {"embedding_model": "bge-m3"}, "image_description": {"server_url": "http://h/v1"}})


@pytest.mark.parametrize("key", ["model", "prompt", "seed", "temperature", "max_tokens"])
def test_configuration_naming_a_description_setting_is_refused(key):
    config = {"rag": {"embedding_model": "bge-m3"}, "image_description": {"server_url": "http://h/v1", key: "x"}}
    with pytest.raises(PipelineModelError, match=key):
        check_pipeline_model(config)


def test_configuration_naming_the_pipeline_model_passes():
    check_pipeline_model(_config_naming("bge-m3"))  # no exception


def test_configuration_naming_another_model_is_refused():
    with pytest.raises(PipelineModelError, match="'bge-m3'.*'mxbai-embed-large'"):
        check_pipeline_model(_config_naming("mxbai-embed-large"))
