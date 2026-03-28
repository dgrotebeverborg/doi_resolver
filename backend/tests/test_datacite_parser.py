from app.connectors.datacite import DataCiteConnector


def test_datacite_parse_payload() -> None:
    connector = DataCiteConnector()
    payload = {
        "data": {
            "attributes": {
                "doi": "10.5281/zenodo.3727209",
                "titles": [{"title": "A Dataset"}],
                "types": {"resourceTypeGeneral": "Dataset"},
                "publicationYear": 2020,
                "publisher": "Zenodo",
                "language": "en",
                "descriptions": [{"descriptionType": "Abstract", "description": "Dataset abstract"}],
                "subjects": [{"subject": "Climate"}],
                "state": "findable",
                "relatedIdentifiers": [
                    {
                        "relationType": "IsVersionOf",
                        "relatedIdentifierType": "DOI",
                        "relatedIdentifier": "10.5281/zenodo.3727000",
                    }
                ],
                "creators": [
                    {
                        "name": "Ada Lovelace",
                        "givenName": "Ada",
                        "familyName": "Lovelace",
                        "nameIdentifiers": [
                            {
                                "nameIdentifierScheme": "ORCID",
                                "nameIdentifier": "https://orcid.org/0000-0000-0000-0001",
                            }
                        ],
                        "affiliation": [
                            {
                                "name": "Joint Research Center",
                                "affiliationIdentifier": "https://ror.org/03yrm5c26",
                                "affiliationIdentifierScheme": "ROR",
                            }
                        ],
                    }
                ],
                "alternateIdentifiers": [
                    {
                        "alternateIdentifierType": "URL",
                        "alternateIdentifier": "https://example.org/resource",
                    }
                ],
                "url": "https://doi.org/10.5281/zenodo.3727209",
            }
        }
    }

    result = connector.parse_payload(payload)

    assert result.status == "success"
    assert result.publication is not None
    assert result.publication.publication_type == "Dataset"
    assert result.publication.record_status == "findable"
    assert result.publication.related_identifiers
    assert result.authors[0].full_name == "Ada Lovelace"
    assert any(identifier.type == "orcid" for identifier in result.authors[0].identifiers)
    assert result.organizations[0].name == "Joint Research Center"
    assert any(identifier.type == "ror" for identifier in result.organizations[0].identifiers)
    assert any(identifier.type == "url" for identifier in result.identifiers)

