from django.db import migrations


def distinguish_accents(apps, schema_editor):
    # SQLite already compares normalized names exactly. The project's MySQL
    # default, utf8mb4_unicode_ci, folds accents in both UNIQUE and WHERE.
    if schema_editor.connection.vendor == 'mysql':
        schema_editor.execute(
            'ALTER TABLE tags MODIFY name VARCHAR(32) CHARACTER SET utf8mb4 '
            'COLLATE utf8mb4_bin NOT NULL'
        )


class Migration(migrations.Migration):
    dependencies = [('devblogg_core', '0002_tag_post_rejection_reason_post_submitted_at_and_more')]
    # Rolling back to accent-insensitive comparison could merge existing names.
    operations = [migrations.RunPython(distinguish_accents, migrations.RunPython.noop, atomic=False)]
