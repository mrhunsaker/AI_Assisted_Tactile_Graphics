from app.privacy import validate_llm_destination


def test_local_only_allows_loopback_ollama():
    validate_llm_destination(
        privacy_mode="local_only", provider="ollama", model="llama3.2-vision",
        ollama_api_base="http://127.0.0.1:11434",
    )


def test_local_only_blocks_hosted_provider():
    try:
        validate_llm_destination(privacy_mode="local_only", provider="openai", model="gpt-4o")
    except PermissionError as exc:
        assert "blocks hosted LLM providers" in str(exc)
    else:
        raise AssertionError("Hosted provider was not blocked.")


def test_local_only_blocks_remote_ollama_endpoint():
    try:
        validate_llm_destination(
            privacy_mode="local_only", provider="ollama", model="llama3.2-vision",
            ollama_api_base="https://ollama.example.com",
        )
    except PermissionError as exc:
        assert "loopback address" in str(exc)
    else:
        raise AssertionError("Remote Ollama endpoint was not blocked.")


def test_local_only_blocks_ollama_cloud_model():
    try:
        validate_llm_destination(
            privacy_mode="local_only", provider="ollama", model="llama3.2-vision:cloud",
        )
    except PermissionError as exc:
        assert "cloud models" in str(exc)
    else:
        raise AssertionError("Ollama cloud model was not blocked.")


def test_provider_mode_explicitly_allows_external_provider():
    validate_llm_destination(privacy_mode="provider", provider="openai", model="gpt-4o")


def test_local_only_rejects_non_loopback_dns_alias():
    try:
        validate_llm_destination(
            privacy_mode="local_only", provider="ollama", model="llama3.2-vision",
            ollama_api_base="http://ollama:11434",
        )
    except PermissionError:
        pass
    else:
        raise AssertionError("Non-loopback host was not blocked.")
