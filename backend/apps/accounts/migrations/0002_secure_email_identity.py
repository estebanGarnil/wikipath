
from django.db import migrations


def create_existing_profiles(apps, schema_editor):
    User = apps.get_model("auth", "User")
    UserProfile = apps.get_model("accounts", "UserProfile")

    alias = schema_editor.connection.alias

    for user_id in (
        User.objects.using(alias)
        .values_list("pk", flat=True)
        .iterator(chunk_size=1000)
    ):
        UserProfile.objects.using(alias).get_or_create(
            user_id=user_id,
        )


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            create_existing_profiles,
            migrations.RunPython.noop,
        ),

        migrations.RunSQL(
            sql="""
                CREATE UNIQUE INDEX wikipath_user_email_ci_unique
                ON auth_user (LOWER(BTRIM(email)))
                WHERE BTRIM(email) <> '';
            """,
            reverse_sql="""
                DROP INDEX IF EXISTS wikipath_user_email_ci_unique;
            """,
        ),
    ]
