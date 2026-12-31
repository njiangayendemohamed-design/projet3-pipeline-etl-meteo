import sqlite3                                       # Importe le module standard de Python permettant d'interagir avec la base de données SQLite
from datetime import datetime, timedelta, timezone   # Importe les classes nécessaires pour lire, décaler et formater les dates et fuseaux horaires

# Définit la fonction utilitaire qui convertit une date UTC (texte SQLite) en heure locale lisible
def utc_vers_local(date_utc_str, decalage_secondes, format_sortie="%d/%m/%Y à %H:%M"):
    # Sécurité : si la date en base est NULL (None), on renvoie "Non disponible"
    if not date_utc_str:
        return "Non disponible"

    # 1. Convertit le texte SQLite ("2026-12-30 10:15:00") en objet date Python
    dt_naif = datetime.strptime(date_utc_str, "%Y-%m-%d %H:%M:%S")

    # 2. Indique à Python que cette date est en temps universel (UTC)
    dt_utc = dt_naif.replace(tzinfo=timezone.utc)

    # 3. Crée le fuseau horaire local à partir du décalage en secondes (ex: 3600 -> UTC+1)
    fuseau_local = timezone(timedelta(seconds=decalage_secondes))

    # 4. Calcule la nouvelle heure locale correspondante
    dt_local = dt_utc.astimezone(fuseau_local)

    # 5. Formate la date locale en texte lisible (par défaut : "30/12/2026 à 11:15")
    return dt_local.strftime(format_sortie)


# Définit la fonction principale chargée d'interroger la base de données et d'afficher les résultats
def afficher_donnees():
    # Ouvre une connexion vers le fichier de base de données SQLite "meteo.db"
    connexion = sqlite3.connect("meteo.db")
    # Permet d'accéder aux colonnes par leur nom (ligne["nom"]) au lieu de leur index (ligne[0])
    connexion.row_factory = sqlite3.Row

    try:
        # --- REQUÊTE 1 : Quel est le dernier relevé de chaque ville ? (nom, date, température, ciel) ---
        # Exécute une requête SQL utilisant une table temporaire (CTE) et une fonction de fenêtrage pour classer les relevés du plus récent au plus ancien par ville
        curseur1 = connexion.execute("""
            WITH result AS (
                SELECT 
                    v.nom,                                      -- Nom de la ville depuis la table 'villes'
                    v.fuseau_horaire,                           -- Décalage horaire en secondes nécessaire à la conversion locale
                    r.date_releve,                              -- Date et heure UTC du relevé
                    r.temperature,                              -- Température ambiante enregistrée
                    r.description_ciel,                         -- État descriptif du ciel
                    ROW_NUMBER() OVER (                         -- Attribue un numéro de rang (1, 2, 3...) à chaque relevé
                        PARTITION BY v.id                       -- Réinitialise le compteur pour chaque ville distincte
                        ORDER BY r.date_releve DESC             -- Trie du relevé le plus récent au plus ancien (le rang 1 est donc le dernier)
                    ) AS Rang_ville
                FROM releves_meteo r                            -- Table principale contenant les mesures météo
                INNER JOIN villes v ON r.ville_id = v.id        -- Jointure reliant chaque relevé à sa ville correspondante
            )
            SELECT 
                nom,
                fuseau_horaire,
                date_releve,
                temperature,
                description_ciel
            FROM result WHERE Rang_ville = 1;                   -- Filtre pour ne conserver que le relevé le plus récent (rang 1) de chaque ville
        """)

        # Récupère l'ensemble des lignes renvoyées par la requête 1 sous forme de liste d'objets Row
        donnee1 = curseur1.fetchall()

        # Vérifie si la liste est vide (aucun relevé en base) et interrompt la fonction le cas échéant
        if not donnee1:
            print("Aucune donnee enregistré dans la base.")
            return

        # Affiche l'en-tête de la première section de résultats
        print("=== 1. le dernier relevé de chaque ville ===")
        # Parcourt chaque ville récupérée dans les résultats
        for donnee in donnee1:
            # Convertit la date UTC stockée en base en heure locale lisible grâce au fuseau horaire de la ville
            heure_locale = utc_vers_local(donnee["date_releve"], donnee["fuseau_horaire"])
            # Affiche de manière formatée le nom, la date locale, la température et l'état du ciel
            print(
                f"Nom: {donnee['nom']} | Date : {heure_locale} | Température: {donnee['temperature']} "
                f"| Ciel: {donnee['description_ciel']}"
            )

        # --- REQUÊTE 2 : Quelles sont les températures moyenne, minimale et maximale par ville ? ---
        # Exécute une requête d'agrégation calculant le nombre de relevés et les statistiques de température par ville
        curseur2 = connexion.execute("""
            SELECT 
                v.nom,                                          -- Nom de la ville
                COUNT(*) AS nb_releves,                         -- Compte le nombre total de relevés enregistrés pour cette ville
                ROUND(AVG(r.temperature), 2) AS Temperature_moyenne, -- Calcule la moyenne des températures arrondie à 2 décimales
                MIN(r.temperature) AS Temperature_minimale,     -- Extrait la température la plus basse enregistrée
                MAX(r.temperature) AS Temperature_maximale      -- Extrait la température la plus élevée enregistrée
            FROM releves_meteo r
            INNER JOIN villes v ON r.ville_id = v.id            -- Relie les relevés aux informations de la ville
            GROUP BY v.id, v.nom                                -- Regroupe les calculs statistiques par ville unique
            ORDER BY v.nom ASC;                                 -- Trie les résultats par ordre alphabétique croissant du nom de ville
                """)
        # Récupère toutes les lignes agrégées par ville
        donnee2 = curseur2.fetchall()

        # Vérifie si des données ont été trouvées avant d'afficher
        if not donnee2:
            print("Aucune donnee enregistré dans la base.")
            return
        
        # Affiche l'en-tête de la deuxième section de résultats
        print("=== 2. les températures moyenne, minimale et maximale par ville ===")
        # Parcourt chaque ville et affiche ses températures moyenne, minimale et maximale
        for donnee in donnee2:
            
            print(
                f"Nom: {donnee['nom']} | Température moyenne : {donnee['Temperature_moyenne']} | Température minimale: {donnee['Temperature_minimale']} "
                f"| Température maximale: {donnee['Temperature_maximale'] }"
            )

        # --- REQUÊTE 3 : Quelle ville a la température ressentie moyenne la plus élevée ? ---
        # Exécute une requête classant les villes par température ressentie moyenne décroissante et ne garde que la première
        curseur3 = connexion.execute("""
            SELECT 
                v.nom,                                          -- Nom de la ville
                ROUND(AVG(r.temp_ressentie), 2) AS Temp_ressentie_moyenne -- Calcule la moyenne de la température ressentie arrondie à 2 décimales
            FROM releves_meteo r
            INNER JOIN villes v ON r.ville_id = v.id            -- Jointure entre relevés et villes
            GROUP BY v.id, v.nom                                -- Regroupe les mesures par ville
            ORDER BY Temp_ressentie_moyenne DESC                -- Trie de la température ressentie la plus élevée à la plus basse
            LIMIT 1;                                            -- Ne conserve que la première ligne (la ville la plus chaude en ressenti)
                """)
        # Récupère uniquement la première (et unique) ligne renvoyée par la requête
        donnee3 = curseur3.fetchone()

        # Vérifie si une ligne a bien été trouvée (renvoie None si la table est vide)
        if not donnee3:
            print("Aucune donnee enregistré dans la base.")
            return

        # Affiche l'en-tête et le résultat de la ville ayant la température ressentie moyenne la plus élevée
        print("=== 3. La ville ayant la température ressentie moyenne la plus élevée ===")
        print(f"Nom: {donnee3['nom']} | Température ressentie moyenne : {donnee3['Temp_ressentie_moyenne']}")

    finally:
        # Ferme systématiquement la connexion à SQLite à la fin de l'exécution, même si une erreur survient
        connexion.close()

# Point d'entrée du script : exécute la fonction afficher_donnees() uniquement si le fichier est lancé directement
if __name__ == "__main__":
    afficher_donnees()
