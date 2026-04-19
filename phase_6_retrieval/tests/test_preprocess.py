from amc_nl_retrieval.query_preprocess import expand_abbreviations_for_embedding, preprocess_for_dense_retrieval


def test_expand_elss():
    q = "What is ELSS lock-in?"
    assert "Equity Linked Savings Scheme" in expand_abbreviations_for_embedding(q)


def test_preprocess_chain():
    out = preprocess_for_dense_retrieval("  SIP  minimum  ")
    assert out.startswith("Systematic Investment Plan")

