# Pipeline ETL Météo pour une Agence de Tourisme

## Contexte métier
Ce projet répond aux besoins d'une **agence de tourisme** souhaitant **collecter à la demande et historiser** les conditions météorologiques de ses principales destinations au Cameroun (**Yaoundé**, **Douala** et **Bafoussam**). 

L'objectif est de centraliser les températures, le ressenti thermique, l'humidité, l'état du ciel ainsi que les heures de lever et coucher du soleil afin d'aider les conseillers voyages à planifier les excursions et informer les clients.

---

## Architecture du pipeline ETL

Le projet suit une architecture **ETL (Extract, Transform, Load)** exécutée en Python :

```text
[ API OpenWeatherMap ] 
         │  (Extraction JSON via requests)
         ▼
[ Transformation Python ] 
         │  (Nettoyage, conversion timestamps -> UTC, gestion des champs facultatifs)
         ▼
[ Base de données SQLite ] 
         │  (Stockage relationnel normalisé dans meteo.db sans doublons)
         ▼
[ Requêtes d'analyse SQL ] 
            (Agrégations, jointures et conversion en heure locale à l'affichage)
```

### Structure des fichiers
* `schema.sql` : Définition des tables relationnelles et contraintes d'intégrité.
* `creer_base.py` : Script d'initialisation de la base de données `meteo.db`.
* `collecte.py` : Pipeline principal d'appel API, de transformation et d'insertion.
* `requetes.py` : Script d'analyse et de restitution des données météo en heure locale.
* `requirements.txt` : Liste des dépendances Python externes.
* `.env` : Fichier local contenant la clé API (ignoré par Git).

---

## Modèle de données (SQLite)

Pour éviter la redondance des données géographiques à chaque relevé, la base est normalisée en **deux tables** reliées par une clé étrangère (`ville_id`) :

### 1. Table `villes` (données statiques)

| Colonne | Type SQLite | Contraintes | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY` | Identifiant officiel de la ville (ex. `2220957` pour Yaoundé). |
| `nom` | `TEXT` | `NOT NULL` | Nom officiel de la destination. |
| `pays` | `TEXT` | `NOT NULL` | Code pays ISO (ex. `CM`). |
| `latitude` | `REAL` | `NULL` | Latitude géographique. |
| `longitude` | `REAL` | `NULL` | Longitude géographique. |
| `fuseau_horaire` | `INTEGER` | `NOT NULL` | Décalage en secondes par rapport à UTC (ex. `3600` pour UTC+1). |

### 2. Table `releves_meteo` (données dynamiques)

| Colonne | Type SQLite | Contraintes | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Identifiant technique unique du relevé. |
| `ville_id` | `INTEGER` | `NOT NULL`, `FOREIGN KEY` → `villes(id)` | Référence vers la ville concernée. |
| `date_releve` | `TEXT` | `NOT NULL`, `UNIQUE (ville_id, date_releve)` | Date et heure **UTC** du relevé (format ISO 8601). |
| `description_ciel` | `TEXT` | `NOT NULL` | Description météo en français (issue de `weather[0].description`). |
| `temperature` | `REAL` | `NOT NULL` | Température ambiante en degrés Celsius (°C). |
| `temp_ressentie` | `REAL` | `NULL` | Température ressentie en °C (`feels_like`). |
| `humidite` | `INTEGER` | `NULL` | Taux d'humidité en pourcentage (%). |
| `lever_soleil` | `TEXT` | `NULL` | Date et heure **UTC** du lever du soleil. |
| `coucher_soleil` | `TEXT` | `NULL` | Date et heure **UTC** du coucher du soleil. |

---

## Installation et exécution

### 1. Cloner le projet et installer les dépendances
```bash
git clone <url-de-votre-depot>
cd MonParcoursData/Projet/projet3-api-sql-meteo
pip install -r requirements.txt
```

### 2. Configuration du fichier `.env`
Créez un fichier `.env` à la racine du projet et ajoutez-y votre clé API OpenWeatherMap :
```env
OPENWEATHER_API_KEY=votre_cle_api_openweathermap_ici
```

### 3. Lancer le pipeline
```bash
# Étape 1 : Créer la base de données et les tables (à faire une seule fois)
python creer_base.py

# Étape 2 : Collecter, transformer et insérer les relevés météo
python collecte.py

# Étape 3 : Consulter les statistiques et les derniers relevés en heure locale
python requetes.py
```

---

## Ce que j'ai appris sur ce projet

* **Gestion des doublons et idempotence :** Relancer le script de collecte plusieurs fois sur le même relevé aurait pu dupliquer les lignes. La contrainte composite `UNIQUE (ville_id, date_releve)` couplée à la clause SQL `ON CONFLICT(...) DO NOTHING` permet d'ignorer proprement les doublons sans bloquer le script.
* **Normalisation temporelle (UTC vs Heure Locale) :** L'API fournit des timestamps Unix en UTC (`dt`, `sunrise`, `sunset`). Stocker toutes les dates en **UTC** au format ISO 8601 (`YYYY-MM-DD HH:MM:SS`) garantit un tri chronologique fiable en base et évite toute ambiguïté. La conversion en heure locale (`UTC+1`) est effectuée uniquement lors de l'affichage final.
* **Instabilité des noms et coordonnées de l'API :** Lors d'un appel par coordonnées GPS (`lat`/`lon`), l'API peut renvoyer le nom d'un quartier proche plutôt que celui de la ville (par exemple *Akwa* au lieu de *Douala*). Fixer les identifiants (`id`) et noms de référence dans le script garantit l'intégrité du référentiel `villes`.
* **Extraction JSON et tolérance aux pannes :** Les valeurs facultatives sont lues avec `.get()`. Si une donnée obligatoire manque, l'erreur est notée dans les logs et le pipeline passe à la ville suivante.
