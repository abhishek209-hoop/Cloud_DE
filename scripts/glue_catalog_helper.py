"""Shared Glue Data Catalog helper for registering Athena CSV external tables."""

from botocore.exceptions import ClientError


def register_csv_table(
    glue_client,
    database: str,
    table_name: str,
    s3_location: str,
    columns: list[str],
) -> None:
    """Create or update an Athena-queryable OpenCSVSerde external table."""
    cols = [{"Name": col, "Type": "string"} for col in columns]
    table_input = {
        "Name": table_name,
        "TableType": "EXTERNAL_TABLE",
        "Parameters": {
            "classification": "csv",
            "skip.header.line.count": "1",
            "EXTERNAL": "TRUE",
        },
        "StorageDescriptor": {
            "Columns": cols,
            "Location": s3_location,
            "InputFormat": "org.apache.hadoop.mapred.TextInputFormat",
            "OutputFormat": "org.apache.hadoop.hive.ql.io.HiveIgnoreKeyTextOutputFormat",
            "SerdeInfo": {
                "SerializationLibrary": "org.apache.hadoop.hive.serde2.OpenCSVSerde",
                "Parameters": {
                    "separatorChar": ",",
                    "quoteChar": '"',
                    "escapeChar": "\\",
                },
            },
        },
    }

    try:
        glue_client.get_table(DatabaseName=database, Name=table_name)
        glue_client.update_table(DatabaseName=database, TableInput=table_input)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") == "EntityNotFoundException":
            glue_client.create_table(DatabaseName=database, TableInput=table_input)
        else:
            raise
