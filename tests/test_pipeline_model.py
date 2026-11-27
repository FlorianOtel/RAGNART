"""
Tests for the pipeline-to-model declaration in ragnart/schema.py: PIPELINE_MODELS and
check_pipeline_model(). A configuration naming any model other than the one the p1 pipeline was
built with is refused.
"""

from __future__ import annotations

import pytest

from ragnart.schema import PIPELINE_MODELS, PIPELINE_VERSION_P1, PipelineModelError, check_pipeline_model


def _config_naming(model: str) -> dict:
    """The smallest configuration shape check_pipeline_model() reads: rag.embedding_model."""
    return {"rag": {"embedding_model": model}}


def test_p1_is_declared_to_use_bge_m3():
    assert PIPELINE_MODELS == {PIPELINE_VERSION_P1: "bge-m3"}


def test_configuration_naming_the_pipeline_model_passes():
    check_pipeline_model(_config_naming("bge-m3"))  # no exception


def test_configuration_naming_another_model_is_refused():
    with pytest.raises(PipelineModelError, match="'bge-m3'.*'mxbai-embed-large'"):
        check_pipeline_model(_config_naming("mxbai-embed-large"))
