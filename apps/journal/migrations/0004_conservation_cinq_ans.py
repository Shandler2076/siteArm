"""18/12/2026 : durée de conservation du journal (dossier APDP : 5 ans).

La base refuse toujours toute MODIFICATION du journal, et tout EFFACEMENT d'une entrée de
moins de 5 ans : même un appel direct à la base ne peut pas effacer un journal récent. Seules
les entrées de plus de 5 ans peuvent être effacées (tâche quotidienne appliquer_conservation).
"""

from django.db import migrations

TABLE = "journal_entreejournal"

POSTGRES = """
CREATE OR REPLACE FUNCTION journal_immuable() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' AND OLD.date < now() - interval '5 years' THEN
        RETURN OLD;
    END IF;
    RAISE EXCEPTION 'Le journal ne peut être ni modifié ni effacé.';
END;
$$ LANGUAGE plpgsql;
"""
POSTGRES_RETOUR = """
CREATE OR REPLACE FUNCTION journal_immuable() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'Le journal ne peut être ni modifié ni effacé.';
END;
$$ LANGUAGE plpgsql;
"""
SQLITE = [
    "DROP TRIGGER IF EXISTS journal_pas_d_effacement;",
    f"""CREATE TRIGGER journal_pas_d_effacement BEFORE DELETE ON {TABLE}
        WHEN OLD.date >= datetime('now', '-5 years')
        BEGIN SELECT RAISE(ABORT, 'Le journal ne peut pas être effacé.'); END;""",
]
SQLITE_RETOUR = [
    "DROP TRIGGER IF EXISTS journal_pas_d_effacement;",
    f"""CREATE TRIGGER journal_pas_d_effacement BEFORE DELETE ON {TABLE}
        BEGIN SELECT RAISE(ABORT, 'Le journal ne peut pas être effacé.'); END;""",
]


def _executer(schema_editor, postgres, sqlite):
    vendeur = schema_editor.connection.vendor
    if vendeur == "postgresql":
        schema_editor.execute(postgres)
    elif vendeur == "sqlite":
        for sql in sqlite:
            schema_editor.execute(sql)


def creer(apps, schema_editor):
    _executer(schema_editor, POSTGRES, SQLITE)


def supprimer(apps, schema_editor):
    _executer(schema_editor, POSTGRES_RETOUR, SQLITE_RETOUR)


class Migration(migrations.Migration):
    dependencies = [("journal", "0003_journal_immuable_en_base")]

    operations = [migrations.RunPython(creer, supprimer)]
