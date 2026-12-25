import pandas as pd
import pytest

from great_generator import generate_nested


def test_nested_two_level_auto_fk():
    """Two-level nesting, FK auto-inferred."""
    spec = {
        "faculty": {
            "schema": "faculty_id int primary key, name string",
            "rows": 10,
            "children": {
                "subject": {
                    "schema": "subject_id int primary key, title string",
                    "rows": 20,
                }
            },
        }
    }
    data = generate_nested(spec)

    assert "faculty" in data
    assert "subject" in data
    assert "faculty_id" in data["subject"].columns
    assert len(data["faculty"]) == 10
    assert len(data["subject"]) == 20


def test_nested_two_level_explicit_fk():
    """Two-level nesting, FK explicit."""
    spec = {
        "faculty": {
            "schema": "faculty_id int primary key, name string",
            "rows": 10,
            "children": {
                "subject": {
                    "schema": "subject_id int primary key, title string",
                    "rows": 20,
                    "fk": "fac_id",
                }
            },
        }
    }
    data = generate_nested(spec)

    assert "fac_id" in data["subject"].columns
    assert "faculty_id" not in data["subject"].columns


def test_nested_three_level():
    """Three-level nesting (grandparent -> parent -> child)."""
    spec = {
        "faculty": {
            "schema": "faculty_id int primary key, name string",
            "rows": 5,
            "children": {
                "subject": {
                    "schema": "subject_id int primary key, title string",
                    "rows": 10,
                    "children": {
                        "enrollment": {
                            "schema": "enrollment_id int primary key, grade string",
                            "rows": 20,
                        }
                    },
                }
            },
        }
    }
    data = generate_nested(spec)

    assert "faculty" in data
    assert "subject" in data
    assert "enrollment" in data
    assert "faculty_id" in data["subject"].columns
    assert "subject_id" in data["enrollment"].columns


def test_nested_fk_already_present():
    """FK column already present in child schema (no duplicate injection)."""
    spec = {
        "faculty": {
            "schema": "faculty_id int primary key, name string",
            "rows": 5,
            "children": {
                "subject": {
                    "schema": "subject_id int primary key, faculty_id int, title string",
                    "rows": 10,
                }
            },
        }
    }
    data = generate_nested(spec)

    # Should not have "faculty_id int, faculty_id int" or similar duplication
    # Check if column exists only once
    cols = data["subject"].columns.tolist()
    assert cols.count("faculty_id") == 1


def test_nested_top_level_no_children():
    """Top-level tables with no children (passthrough)."""
    spec = {
        "student": {"schema": "student_id int primary key, name string", "rows": 10},
        "course": {"schema": "course_id int primary key, name string", "rows": 5},
    }
    data = generate_nested(spec)

    assert "student" in data
    assert "course" in data
    assert len(data["student"]) == 10
    assert len(data["course"]) == 5


def test_nested_invalid_missing_schema():
    """Invalid nesting (missing schema key) raises a clear ValueError."""
    spec = {
        "faculty": {
            "rows": 10,  # missing schema
        }
    }
    with pytest.raises(ValueError, match="missing the required 'schema' key"):
        generate_nested(spec)


def test_nested_row_counts_respected():
    """Row counts respected per-node."""
    spec = {
        "faculty": {
            "schema": "faculty_id int primary key, name string",
            "rows": 15,
            "children": {
                "subject": {
                    "schema": "subject_id int primary key, title string",
                    "rows": 42,
                }
            },
        }
    }
    data = generate_nested(spec)

    assert len(data["faculty"]) == 15
    assert len(data["subject"]) == 42


def test_nested_seed_deterministic():
    """seed produces deterministic output."""
    spec = {
        "faculty": {
            "schema": "faculty_id int primary key, name string",
            "rows": 10,
            "children": {
                "subject": {
                    "schema": "subject_id int primary key, title string",
                    "rows": 20,
                }
            },
        }
    }
    data1 = generate_nested(spec, seed=42)
    data2 = generate_nested(spec, seed=42)

    pd.testing.assert_frame_equal(data1["faculty"], data2["faculty"])
    pd.testing.assert_frame_equal(data1["subject"], data2["subject"])


def test_nested_custom_parent_primary_key():
    spec = {
        "faculty": {
            "schema": "faculty_key int primary key, name string",
            "rows": 5,
            "children": {
                "subject": {"schema": "subject_id int primary key, title string", "rows": 10}
            },
        }
    }

    data = generate_nested(spec, seed=7)

    assert "faculty_key" in data["faculty"].columns
    assert "faculty_id" in data["subject"].columns
    assert set(data["subject"]["faculty_id"]).issubset(set(data["faculty"]["faculty_key"]))


def test_nested_custom_foreign_key():
    spec = {
        "faculty": {
            "schema": "faculty_id int primary key",
            "children": {
                "subject": {
                    "schema": "subject_id int primary key, title string",
                    "fk": "faculty_ref",
                }
            },
        }
    }

    data = generate_nested(spec, seed=7)
    assert "faculty_ref" in data["subject"].columns


def test_nested_invalid_children_type():
    spec = {"faculty": {"schema": "faculty_id int primary key", "children": None}}

    with pytest.raises(ValueError, match="'children' must be a mapping"):
        generate_nested(spec)


def test_nested_duplicate_table_name():
    spec = {
        "faculty": {
            "schema": "faculty_id int primary key",
            "children": {"subject": {"schema": "subject_id int primary key"}},
        },
        "subject": {"schema": "subject_id int primary key"},
    }

    with pytest.raises(ValueError, match="Duplicate table name 'subject'"):
        generate_nested(spec)


def test_nested_existing_foreign_key_is_used_for_generation():
    spec = {
        "faculty": {
            "schema": "faculty_id int primary key",
            "rows": 5,
            "children": {
                "subject": {
                    "schema": "subject_id int primary key, faculty_id int",
                    "rows": 20,
                }
            },
        }
    }

    data = generate_nested(spec, seed=11)

    assert set(data["subject"]["faculty_id"]).issubset(set(data["faculty"]["faculty_id"]))
    assert data["subject"]["faculty_id"].nunique() <= 5


def test_nested_existing_foreign_key_type_mismatch():
    spec = {
        "faculty": {
            "schema": "faculty_id int primary key",
            "children": {
                "subject": {
                    "schema": "subject_id int primary key, faculty_id string",
                }
            },
        }
    }

    with pytest.raises(ValueError, match="incompatible integer key type 'string'.*has type 'int'"):
        generate_nested(spec)


def test_nested_inline_reference():
    spec = {
        "faculty": {
            "schema": "faculty_id int primary key",
            "rows": 5,
            "children": {
                "subject": {
                    "schema": "subject_id int primary key, faculty_id int references faculty.faculty_id",
                    "rows": 20,
                }
            },
        }
    }
    data = generate_nested(spec, seed=7)
    assert data["subject"].columns.tolist().count("faculty_id") == 1
    assert set(data["subject"]["faculty_id"]).issubset(data["faculty"]["faculty_id"])


def test_nested_inline_reference_to_later_table():
    spec = {
        "faculty": {
            "schema": "faculty_id int primary key, campus_id int references campus.campus_id",
            "rows": 5,
            "children": {"subject": {"schema": "subject_id int primary key", "rows": 10}},
        },
        "campus": {"schema": "campus_id int primary key", "rows": 3},
    }
    data = generate_nested(spec, seed=7)
    assert set(data["faculty"]["campus_id"]).issubset(data["campus"]["campus_id"])


@pytest.mark.parametrize("dtype", ["string", "uuid", "varchar(24)", "decimal(12, 2)"])
def test_nested_rejects_unsupported_primary_key_types(dtype):
    spec = {
        "faculty": {
            "schema": f"faculty_key {dtype} primary key",
            "rows": 5,
            "children": {"subject": {"schema": "subject_id int primary key", "rows": 20}},
        }
    }

    with pytest.raises(ValueError, match="integer primary keys only.*faculty_key"):
        generate_nested(spec, seed=7)


@pytest.mark.parametrize(
    ("declared_target", "expected_parent", "message"),
    [
        ("campus.campus_id", "faculty.faculty_id", "campus.campus_id"),
        ("faculty.alt_id", "faculty.faculty_id", "faculty.alt_id"),
    ],
)
def test_nested_rejects_conflicting_inline_foreign_key_targets(
    declared_target, expected_parent, message
):
    campus = {"campus": {"schema": "campus_id int primary key", "rows": 5}}
    faculty = {
        "faculty": {
            "schema": "faculty_id int primary key, alt_id int",
            "rows": 1,
            "children": {
                "subject": {
                    "schema": (
                        "subject_id int primary key, "
                        f"faculty_id int REFERENCES {declared_target}"
                    ),
                    "rows": 20,
                }
            },
        }
    }
    spec = {**campus, **faculty}

    with pytest.raises(ValueError) as exc_info:
        generate_nested(spec, seed=7)

    error = str(exc_info.value)
    assert "subject.faculty_id" in error
    assert message in error
    assert expected_parent in error


def test_nested_matching_inline_reference_is_not_duplicated():
    from great_generator.schemas.nested import flatten_nested_spec

    spec = {
        "faculty": {
            "schema": "faculty_id int primary key",
            "rows": 5,
            "children": {
                "subject": {
                    "schema": (
                        "subject_id int primary key, "
                        "faculty_id int REFERENCES faculty.faculty_id"
                    ),
                    "rows": 20,
                }
            },
        }
    }

    tables, relationships = flatten_nested_spec(spec)
    assert not any("subject.faculty_id" in relationship for relationship in relationships)

    data = generate_nested(spec, seed=7)
    assert len(data["faculty"]) == 5
    assert len(data["subject"]) == 20
    assert data["faculty"]["faculty_id"].is_unique
    assert data["faculty"]["faculty_id"].notna().all()
    assert set(data["subject"]["faculty_id"]).issubset(set(data["faculty"]["faculty_id"]))


def test_nested_unrelated_inline_foreign_key_is_preserved():
    spec = {
        "campus": {"schema": "campus_id int primary key", "rows": 5},
        "faculty": {
            "schema": ("faculty_id int primary key, " "campus_id int REFERENCES campus.campus_id"),
            "rows": 3,
            "children": {
                "subject": {
                    "schema": "subject_id int primary key",
                    "rows": 20,
                }
            },
        },
    }

    data = generate_nested(spec, seed=7)
    assert set(data["faculty"]["campus_id"]).issubset(set(data["campus"]["campus_id"]))
    assert set(data["subject"]["faculty_id"]).issubset(set(data["faculty"]["faculty_id"]))


def test_nested_integer_primary_keys_preserve_generated_types_and_integrity():
    spec = {
        "faculty": {
            "schema": "faculty_key bigint primary key",
            "rows": 5,
            "children": {"subject": {"schema": "subject_id int primary key", "rows": 20}},
        }
    }

    data = generate_nested(spec, seed=7)
    parent_keys = data["faculty"]["faculty_key"]
    child_keys = data["subject"]["faculty_id"]

    assert len(parent_keys) == 5
    assert len(child_keys) == 20
    assert parent_keys.is_unique
    assert parent_keys.notna().all()
    assert str(parent_keys.dtype) == "int64"
    assert str(child_keys.dtype) == "int64"
    assert set(child_keys).issubset(set(parent_keys))


def test_nested_rejects_boolean_primary_keys():
    spec = {
        "faculty": {
            "schema": "faculty_id boolean primary key",
            "rows": 5,
            "children": {"subject": {"schema": "subject_id int primary key"}},
        }
    }

    with pytest.raises(ValueError, match="integer primary keys only"):
        generate_nested(spec, seed=7)


def test_nested_spark_integer_keys_preserve_schema_and_integrity():
    pytest.importorskip("pyspark")
    from pyspark.sql import SparkSession
    from pyspark.sql.types import LongType

    spark = (
        SparkSession.builder.master("local[1]")
        .appName("great-generator-nested-test")
        .config("spark.ui.enabled", "false")
        .config("spark.driver.host", "127.0.0.1")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    try:
        spec = {
            "faculty": {
                "schema": "faculty_key bigint primary key",
                "rows": 5,
                "children": {"subject": {"schema": "subject_id int primary key", "rows": 20}},
            }
        }
        data = generate_nested(spec, engine="spark", spark=spark, seed=7)
        faculty = data["faculty"]
        subject = data["subject"]

        assert faculty.count() == 5
        assert subject.count() == 20
        assert isinstance(faculty.schema["faculty_key"].dataType, LongType)
        assert isinstance(subject.schema["faculty_id"].dataType, LongType)
        parent_keys = {row[0] for row in faculty.select("faculty_key").collect()}
        child_keys = {row[0] for row in subject.select("faculty_id").collect()}
        assert child_keys.issubset(parent_keys)
        assert faculty.select("faculty_key").distinct().count() == 5
        assert faculty.filter("faculty_key IS NULL").count() == 0
    finally:
        spark.stop()


def test_nested_spark_rejects_unsupported_primary_key_before_session_creation():
    spec = {
        "faculty": {
            "schema": "faculty_key uuid primary key",
            "rows": 5,
            "children": {"subject": {"schema": "subject_id int primary key"}},
        }
    }

    with pytest.raises(ValueError, match="integer primary keys only"):
        generate_nested(spec, engine="spark", seed=7)


@pytest.mark.parametrize(
    ("parent_type", "child_type"),
    [("integer", "int"), ("int", "INTEGER"), ("bigint", "long")],
)
def test_nested_fk_accepts_type_aliases(parent_type, child_type):
    spec = {
        "faculty": {
            "schema": f"faculty_id {parent_type} primary key",
            "rows": 5,
            "children": {
                "subject": {
                    "schema": f"subject_id int primary key, faculty_id {child_type}",
                    "rows": 10,
                }
            },
        }
    }
    data = generate_nested(spec, seed=7)
    assert set(data["subject"]["faculty_id"]).issubset(data["faculty"]["faculty_id"])


def test_nested_normalizes_table_names():
    spec = {
        " faculty ": {
            "schema": "faculty_id int primary key",
            "rows": 5,
            "children": {" subject ": {"schema": "subject_id int primary key", "rows": 10}},
        }
    }
    data = generate_nested(spec, seed=7)
    assert set(data) == {"faculty", "subject"}
    assert set(data["subject"]["faculty_id"]).issubset(data["faculty"]["faculty_id"])


def test_nested_normalized_name_collision():
    spec = {
        "faculty": {
            "schema": "faculty_id int primary key",
            "children": {" subject ": {"schema": "subject_id int primary key"}},
        },
        "subject": {"schema": "subject_id int primary key"},
    }
    with pytest.raises(ValueError, match="Duplicate table name 'subject'"):
        generate_nested(spec)


@pytest.mark.parametrize("inline_reference", [False, True], ids=["inferred", "inline"])
@pytest.mark.parametrize("child_rows", [1, 5], ids=["one-child", "more-children-than-parent"])
def test_nested_rejects_shared_child_primary_and_foreign_key(inline_reference, child_rows):
    reference = " REFERENCES faculty.faculty_id" if inline_reference else ""
    spec = {
        "faculty": {
            "schema": "faculty_id int primary key",
            "rows": 1,
            "children": {
                "subject": {
                    "schema": f"faculty_id int primary key{reference}",
                    "rows": child_rows,
                }
            },
        }
    }

    with pytest.raises(ValueError, match="Shared child PK/FK columns are not supported"):
        generate_nested(spec, seed=13)


def test_nested_rejects_shared_pk_fk_with_custom_key_names():
    spec = {
        "faculty": {
            "schema": "faculty_key integer primary key",
            "rows": 2,
            "children": {
                "subject": {
                    "schema": "faculty_key int primary key",
                    "rows": 2,
                    "fk": "faculty_key",
                }
            },
        }
    }

    with pytest.raises(ValueError, match="subject.faculty_key.*child primary key"):
        generate_nested(spec, seed=13)


@pytest.mark.parametrize("dtype", ["point", "POINT"])
def test_nested_rejects_point_primary_key_exactly(dtype):
    spec = {
        "faculty": {
            "schema": f"faculty_id {dtype} primary key",
            "rows": 2,
            "children": {"subject": {"schema": "subject_id int primary key", "rows": 3}},
        }
    }

    with pytest.raises(ValueError, match="integer primary keys only.*faculty_id"):
        generate_nested(spec, seed=13)


@pytest.mark.parametrize("dtype", ["point", "POINT"])
def test_nested_rejects_point_foreign_key_exactly(dtype):
    spec = {
        "faculty": {
            "schema": "faculty_id int primary key",
            "rows": 2,
            "children": {
                "subject": {
                    "schema": f"subject_id int primary key, faculty_id {dtype}",
                    "rows": 3,
                }
            },
        }
    }

    with pytest.raises(ValueError, match="incompatible integer key type '" + dtype):
        generate_nested(spec, seed=13)


def test_nested_spark_rejects_shared_pk_fk_before_session_creation():
    spec = {
        "faculty": {
            "schema": "faculty_id int primary key",
            "rows": 1,
            "children": {
                "subject": {
                    "schema": "faculty_id int primary key REFERENCES faculty.faculty_id",
                    "rows": 5,
                }
            },
        }
    }

    with pytest.raises(ValueError, match="Shared child PK/FK columns are not supported"):
        generate_nested(spec, engine="spark", seed=13)


def test_nested_junction_table_supports_multiple_parent_foreign_keys():
    spec = {
        "student": {
            "schema": "student_id int primary key",
            "rows": 4,
            "children": {
                "enrollment": {
                    "schema": (
                        "enrollment_id int primary key, "
                        "course_id int REFERENCES course.course_id"
                    ),
                    "rows": 12,
                }
            },
        },
        "course": {"schema": "course_id integer primary key", "rows": 3},
    }

    first = generate_nested(spec, seed=29)
    second = generate_nested(spec, seed=29)
    enrollment = first["enrollment"]

    assert len(first["student"]) == 4
    assert len(first["course"]) == 3
    assert len(enrollment) == 12
    assert first["student"]["student_id"].is_unique
    assert first["course"]["course_id"].is_unique
    assert enrollment["enrollment_id"].is_unique
    assert set(enrollment["student_id"]).issubset(set(first["student"]["student_id"]))
    assert set(enrollment["course_id"]).issubset(set(first["course"]["course_id"]))
    pd.testing.assert_frame_equal(first["enrollment"], second["enrollment"])


@pytest.mark.parametrize("engine", ["pandas", "spark"])
def test_nested_rejects_nonempty_child_with_empty_parent_before_engine_start(engine):
    spec = {
        "parent": {
            "schema": "parent_id int primary key",
            "rows": 0,
            "children": {"child": {"schema": "child_id int primary key", "rows": 2}},
        }
    }

    with pytest.raises(ValueError, match="references empty parent table 'parent'"):
        generate_nested(spec, engine=engine, seed=7)


def test_nested_allows_empty_parent_and_empty_child():
    spec = {
        "parent": {
            "schema": "parent_id int primary key",
            "rows": 0,
            "children": {"child": {"schema": "child_id int primary key", "rows": 0}},
        }
    }

    data = generate_nested(spec, seed=7)
    assert len(data["parent"]) == 0
    assert len(data["child"]) == 0
    assert "parent_id" in data["child"].columns


def test_nested_spark_junction_table_preserves_multiple_parent_foreign_keys():
    pytest.importorskip("pyspark")
    from pyspark.sql import SparkSession

    spark = (
        SparkSession.builder.master("local[1]")
        .appName("great-generator-nested-junction-test")
        .config("spark.ui.enabled", "false")
        .config("spark.driver.host", "127.0.0.1")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    try:
        spec = {
            "student": {
                "schema": "student_id int primary key",
                "rows": 4,
                "children": {
                    "enrollment": {
                        "schema": (
                            "enrollment_id int primary key, "
                            "course_id int REFERENCES course.course_id"
                        ),
                        "rows": 12,
                    }
                },
            },
            "course": {"schema": "course_id integer primary key", "rows": 3},
        }
        data = generate_nested(spec, engine="spark", spark=spark, seed=29)
        student = data["student"]
        course = data["course"]
        enrollment = data["enrollment"]

        assert student.count() == 4
        assert course.count() == 3
        assert enrollment.count() == 12
        assert student.select("student_id").distinct().count() == 4
        assert course.select("course_id").distinct().count() == 3
        assert enrollment.select("enrollment_id").distinct().count() == 12
        student_ids = {row[0] for row in student.select("student_id").collect()}
        course_ids = {row[0] for row in course.select("course_id").collect()}
        enrollment_student_ids = {
            row[0] for row in enrollment.select("student_id").distinct().collect()
        }
        enrollment_course_ids = {
            row[0] for row in enrollment.select("course_id").distinct().collect()
        }
        assert enrollment_student_ids.issubset(student_ids)
        assert enrollment_course_ids.issubset(course_ids)
    finally:
        spark.stop()
