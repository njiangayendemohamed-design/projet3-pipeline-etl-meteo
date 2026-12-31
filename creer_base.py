import sqlite3  # Importe le module standard de Python permettant de créer et gérer des bases de données SQLite

# Ouvre une connexion vers le fichier "meteo.db" (le crée automatiquement sur le disque s'il n'existe pas encore)
connexion = sqlite3.connect("meteo.db")

try:
    # Démarre un bloc transactionnel : valide (COMMIT) automatiquement les modifications si tout réussit, ou annule (ROLLBACK) en cas d'erreur
    with connexion:
        # 1. Lecture et exécution du schéma SQL
        # Ouvre le fichier "schema.sql" en mode lecture ("r") avec l'encodage UTF-8 et garantit sa fermeture automatique après lecture
        with open("schema.sql", "r", encoding="utf-8") as fichier:
            # Lit tout le contenu texte du fichier SQL et exécute l'ensemble des instructions (PRAGMA, CREATE TABLE...) d'un seul coup
            connexion.executescript(fichier.read())

        # 2. Vérification des tables créées
        # Interroge la table système interne 'sqlite_master' pour récupérer le nom et le code SQL de création des tables utilisateur (en ignorant les tables internes commençant par 'sqlite_')
        curseur = connexion.execute("""
            SELECT name, sql 
            FROM sqlite_master 
            WHERE type = 'table' AND name NOT LIKE 'sqlite_%';
        """)

        # Récupère toutes les lignes renvoyées par la requête sous forme de liste de tuples (nom_table, requete_creation) et parcourt chaque table
        for nom_table, requete_creation in curseur.fetchall():
            # Affiche le nom de la table trouvée dans la console
            print(f"--- Table trouvée : {nom_table} ---")
            # Affiche la requête SQL exacte qui a servi à créer cette table
            print(requete_creation)
finally:
    # Ferme systématiquement la connexion à la base de données pour libérer le fichier "meteo.db", même si une erreur est survenue dans le bloc try
    connexion.close()

