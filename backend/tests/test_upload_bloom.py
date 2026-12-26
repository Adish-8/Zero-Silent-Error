from app.upload_bloom import BloomFilter


def test_bloom_filter_detects_added_upload_without_false_positive_for_small_sample():
    bloom = BloomFilter()
    fingerprint = b"synthetic-document-digest"

    assert not bloom.might_contain(fingerprint)
    bloom.add(fingerprint)

    assert bloom.might_contain(fingerprint)
    assert not bloom.might_contain(b"different-synthetic-document")


def test_bloom_filter_can_be_restored_from_persisted_bits():
    bloom = BloomFilter()
    bloom.add(b"synthetic-document-digest")

    restored = BloomFilter(bloom.to_bytes())

    assert restored.might_contain(b"synthetic-document-digest")
    assert len(restored.to_bytes()) == BloomFilter.byte_length()
