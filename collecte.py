# ==============================================================================
# 1. IMPORTS DES BIBLIOTHÈQUES
# ==============================================================================
import os                                          # Accès aux variables d'environnement du système
import json                                        # Sérialisation et écriture des données au format JSON
import logging                                     # Journalisation structurée des événements et erreurs
import sqlite3                                     # Interaction avec la base de données locale SQLite
from datetime import datetime, timezone            # Manipulation et conversion des dates en UTC
import requests                                    # Exécution de requêtes HTTP vers l'API externe
from dotenv import load_dotenv                       # Chargement des secrets depuis le fichier .env

# ==============================================================================
# 2. CONFIGURATION DES LOGS ET CHARGEMENT DE LA CLÉ API
# ==============================================================================
# Configure le format d'affichage des logs (Date/Heure [NIVEAU] Message)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

# Lit le fichier .env à la racine et injecte ses variables dans l'environnement
load_dotenv()

# Récupère la valeur associée à la clé OPENWEATHER_API_KEY
api_key = os.getenv("OPENWEATHER_API_KEY")

# Interrompt immédiatement le programme si la clé est absente ou vide
if not api_key:
    raise ValueError("Erreur : la clé OPENWEATHER_API_KEY est introuvable dans le fichier .env")

logging.info("Clé API chargée avec succès !")

# ==============================================================================
# 3. ÉTAPE E (EXTRACT) : RÉCUPÉRATION DES DONNÉES DEPUIS L'API
# ==============================================================================
def recuperer_donnees_api(lat, lon, appid, units="metric", lang="fr"):
    # Point d'entrée de l'API météo actuelle d'OpenWeatherMap
    url_base = "https://openweathermap.org"
    
    # Dictionnaire des paramètres encodés automatiquement dans l'URL par requests
    parametres = {
        "lat": lat,        # Latitude de la destination
        "lon": lon,        # Longitude de la destination
        "appid": appid,    # Clé d'authentification API
        "units": units,    # Unité métrique (températures en degrés Celsius)
        "lang": lang       # Langue française pour la description du ciel
    }
    
    # Enregistre l'appel dans les logs sans exposer la clé API secrète
    logging.info(f"Envoi d'une requête GET vers : {url_base} (lat={lat}, lon={lon})")
    
    try:
        # Envoie la requête HTTP GET avec un délai maximal d'attente de 10 secondes
        reponse = requests.get(url_base, params=parametres, timeout=10)
        
        # Déclenche une exception HTTPError si le code retour est >= 400 (ex: 401, 404, 500)
        reponse.raise_for_status()
        
        # Décode la réponse JSON brute en dictionnaire Python
        donnees_json = reponse.json()
        
        logging.info("Requête réussie !")
        return donnees_json

    except requests.exceptions.HTTPError:
        # Capture les erreurs renvoyées par le serveur API (clé invalide, quota dépassé...)
        logging.error(f"Erreur HTTP, code statut : {reponse.status_code}")
    except requests.exceptions.ConnectionError:
        # Capture les coupures réseau ou problèmes de résolution DNS
        logging.error("Erreur de connexion : Impossible de joindre le serveur. Vérifie ta connexion Internet.")
    except requests.exceptions.Timeout:
        # Capture le dépassement du délai de 10 secondes
        logging.error("Erreur de timeout : Le serveur a mis trop longtemps à répondre.")
    except Exception as err:
        # Filet de sécurité pour toute autre erreur imprévue en affichant sa classe exacte
        logging.error(f"Erreur imprévue [{type(err).__name__}] : {err}")
    
    # Retourne un dictionnaire vide en cas d'échec pour éviter de faire planter la suite
    return {}

# ==============================================================================
# 4. ÉTAPE T (TRANSFORM) : NETTOYAGE ET NORMALISATION
# ==============================================================================
def ts_vers_utc(ts):
    # Renvoie None si le timestamp est absent (évite une erreur dans fromtimestamp)
    if ts is None:
        return None
    # Convertit les secondes Unix en objet datetime UTC puis en texte ISO 8601
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def transformer(donnees, ville):
    # Extraction sécurisée des sous-dictionnaires (renvoie {} s'ils sont absents)
    main = donnees.get("main", {})
    sys_info = donnees.get("sys", {})

    # Construction du dictionnaire aligné sur les colonnes de la table parente 'villes'
    ville_propre = {
        "id": ville["id"],                     # ID fixe de référence (évite les doublons de quartier)
        "nom": ville["nom"],                   # Nom officiel défini dans notre configuration
        "pays": sys_info["country"],           # Code pays ISO à 2 lettres (ex: 'CM')
        "latitude": ville.get("lat"),          # Latitude fixe (None si absente)
        "longitude": ville.get("lon"),         # Longitude fixe (None si absente)
        "fuseau_horaire": donnees["timezone"]  # Décalage horaire en secondes par rapport à UTC
    }

    # Construction du dictionnaire aligné sur la table enfant 'releves_meteo' (sans l'id auto-incrémenté)
    releve_propre = {
        "ville_id": ville["id"],                                  # Clé étrangère pointant vers villes(id)
        "date_releve": ts_vers_utc(donnees["dt"]),                # Horodatage UTC du relevé
        "description_ciel": donnees["weather"][0]["description"], # Premier élément de la liste 'weather'
        "temperature": main["temp"],                              # Température ambiante obligatoire (°C)
        "temp_ressentie": main.get("feels_like"),                 # Température ressentie optionnelle
        "humidite": main.get("humidity"),                         # Taux d'humidité optionnel (%)
        "lever_soleil": ts_vers_utc(sys_info.get("sunrise")),     # Heure UTC du lever du soleil
        "coucher_soleil": ts_vers_utc(sys_info.get("sunset"))     # Heure UTC du coucher du soleil
    }

    # Retourne le tuple contenant les deux dictionnaires prêts pour l'insertion SQL
    return ville_propre, releve_propre

# ==============================================================================
# 5. ÉTAPE L (LOAD) : INSERTION DANS SQLITE SANS DOUBLONS
# ==============================================================================
def inserer(connexion, ville, releve):
    # Insère la ville dans la table parente ; ignore silencieusement si l'id existe déjà
    connexion.execute("""
        INSERT INTO villes (id, nom, pays, latitude, longitude, fuseau_horaire)
        VALUES (:id, :nom, :pays, :latitude, :longitude, :fuseau_horaire)
        ON CONFLICT(id) DO NOTHING
    """, ville)

    # Insère le relevé dans la table enfant ; ignore si le couple (ville_id, date_releve) existe déjà
    connexion.execute("""
        INSERT INTO releves_meteo (
            ville_id, date_releve, description_ciel, temperature,
            temp_ressentie, humidite, lever_soleil, coucher_soleil
        )
        VALUES (
            :ville_id, :date_releve, :description_ciel, :temperature,
            :temp_ressentie, :humidite, :lever_soleil, :coucher_soleil
        )
        ON CONFLICT(ville_id, date_releve) DO NOTHING
    """, releve)

# ==============================================================================
# 6. POINT D'ENTRÉE ET ORCHESTRATION DU PIPELINE
# ==============================================================================
if __name__ == "__main__":
    # Référentiel fixe des destinations touristiques à surveiller
    villes = [
        {"id": 2220957, "nom": "Yaoundé", "lat": 3.8667, "lon": 11.5167},
        {"id": 2232593, "nom": "Douala", "lat": 4.0483, "lon": 9.7043},
        {"id": 2235196, "nom": "Bafoussam", "lat": 5.4778, "lon": 10.4176}
    ]

    # Liste destinée à accumuler les réponses brutes pour archivage JSON
    tous_les_resultats = []
    
    # Ouvre la connexion vers le fichier de base de données SQLite
    connexion = sqlite3.connect("meteo.db")
    
    # Active l'application stricte des contraintes de clés étrangères dans SQLite
    connexion.execute("PRAGMA foreign_keys = ON;")

    try:
        print("\n--- Collecte et transformation des données ---")
        # Parcourt chaque destination de la liste
        for ville in villes:
            # 1. Extraction (E) : appelle l'API pour les coordonnées de la ville
            resultats = recuperer_donnees_api(ville['lat'], ville['lon'], api_key)
            
            # Poursuit uniquement si l'API a renvoyé des données valides
            if resultats:
                # Ajoute la réponse brute à la liste d'archive
                tous_les_resultats.append(resultats)

                try:
                    # 2. Transformation (T) : formate les données selon le schéma SQL
                    ville_propre, releve_propre = transformer(resultats, ville)

                    # 3. Chargement (L) : ouvre une transaction SQLite (COMMIT auto si succès, ROLLBACK si erreur)
                    with connexion:
                        inserer(connexion, ville_propre, releve_propre)

                    logging.info(f"Traitement réussi pour {ville['nom']}")
                except (sqlite3.Error, KeyError, IndexError) as err:
                    # Isole l'erreur sur une ville sans interrompre le traitement des villes suivantes
                    logging.error(f"Échec pour {ville['nom']} [{type(err).__name__}] : {err}")



            # Vérifie et affiche le nombre total d'enregistrements présents dans chaque table
            for table in ("villes", "releves_meteo"):
                curseur = connexion.execute(f"SELECT COUNT(*) FROM {table};")
                nb_lignes = curseur.fetchone()[0]
                print(f"Nombre de lignes de la table {table} : {nb_lignes}")

            
            # Écriture unique de toutes les villes après la boucle
            if tous_les_resultats:
                with open("EXAMPLE.json", "w", encoding="utf-8") as f_out:
                    json.dump(tous_les_resultats, f_out, indent=4, ensure_ascii=False)

            # Sauvegarde l'ensemble des réponses JSON brutes dans un fichier local si au moins une requête a réussi
            if tous_les_resultats:
                with open("EXAMPLE.json", "w", encoding="utf-8") as f_out:
                    json.dump(tous_les_resultats, f_out, indent=4, ensure_ascii=False)
                        
    finally:
        # Garantit la fermeture propre de la connexion SQLite même en cas d'erreur critique
        connexion.close()
