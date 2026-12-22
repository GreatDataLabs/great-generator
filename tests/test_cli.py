import json

from great_generator.cli import main


def test_cli_list_domains_outputs_known_domain(capsys):
    exit_code = main(["list-domains"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "banking" in captured.out


def test_cli_describe_outputs_tables(capsys):
    exit_code = main(["describe", "ecommerce"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "customers" in captured.out


def test_cli_generate_writes_output(tmp_path):
    output = tmp_path / "data"

    exit_code = main(
        [
            "gen",
            "banking",
            "--scale",
            "tiny",
            "--seed",
            "42",
            "--out",
            str(output),
            "--format",
            "csv",
        ]
    )

    assert exit_code == 0
    assert (output / "customers" / "customers.csv").exists()


def test_cli_multimodel_writes_manifest_and_target_artifacts(tmp_path):
    contract = tmp_path / "contract.json"
    contract.write_text(
        json.dumps(
            {
                "name": "cli-demo",
                "entities": {
                    "Customer": {
                        "id_attribute": "customer_id",
                        "attributes": {
                            "customer_id": "string",
                            "customer_name": "string",
                        },
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    output = tmp_path / "multimodel"

    exit_code = main(
        [
            "multimodel",
            str(contract),
            "--rows",
            "5",
            "--targets",
            "relational,mongodb",
            "--seed",
            "42",
            "--out",
            str(output),
        ]
    )

    assert exit_code == 0
    assert (output / "manifest.json").exists()
    assert (output / "relational" / "Customer.csv").exists()
    assert (output / "mongodb" / "Customer.jsonl").exists()
