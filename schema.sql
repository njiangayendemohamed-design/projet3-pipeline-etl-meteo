-- Active la vérification stricte des contraintes de clés étrangères dans SQLite (désactivée par défaut)
PRAGMA foreign_keys = ON;

-- Crée la table parente 'villes' (données géographiques statiques) uniquement si elle n'existe pas encore
CREATE TABLE IF NOT EXISTS villes (
    id INTEGER PRIMARY KEY,             -- Clé primaire : identifiant unique officiel OpenWeatherMap de la ville (ex: 2220957)
    nom TEXT NOT NULL,                  -- Nom officiel de la destination touristique (valeur obligatoire)
    pays TEXT NOT NULL,                 -- Code pays ISO à 2 lettres, ex. "CM" (valeur obligatoire)
    latitude REAL,                      -- Coordonnée géographique de latitude en nombre décimal (peut être NULL)
    longitude REAL,                     -- Coordonnée géographique de longitude en nombre décimal (peut être NULL)
    fuseau_horaire INTEGER NOT NULL     -- Décalage horaire en secondes par rapport à UTC, ex. 3600 pour UTC+1 (valeur obligatoire)
);


-- Crée la table enfant 'releves_meteo' (données météorologiques dynamiques) uniquement si elle n'existe pas encore
CREATE TABLE IF NOT EXISTS releves_meteo (
    id INTEGER PRIMARY KEY AUTOINCREMENT, -- Clé primaire technique générée et incrémentée automatiquement à chaque relevé
    ville_id INTEGER NOT NULL,            -- Clé étrangère liant le relevé à une ville existante (valeur obligatoire)
    date_releve TEXT NOT NULL,            -- Horodatage du relevé stocké en UTC au format ISO 8601 : 'YYYY-MM-DD HH:MM:SS' (obligatoire)
    description_ciel TEXT NOT NULL,       -- Description textuelle de l'état du ciel en français (valeur obligatoire)
    temperature REAL NOT NULL,            -- Température ambiante mesurée en degrés Celsius (valeur obligatoire)
    temp_ressentie REAL,                  -- Température ressentie en degrés Celsius (peut être NULL si absente de l'API)
    humidite INTEGER,                     -- Taux d'humidité relative en pourcentage % (peut être NULL si absent)
    lever_soleil TEXT,                    -- Heure du lever du soleil stockée en UTC au format ISO 8601 (peut être NULL)
    coucher_soleil TEXT,                  -- Heure du coucher du soleil stockée en UTC au format ISO 8601 (peut être NULL)
    FOREIGN KEY (ville_id) REFERENCES villes(id) ON DELETE CASCADE, -- Relie 'ville_id' à 'villes(id)' et supprime automatiquement ses relevés si la ville est supprimée
    UNIQUE (ville_id, date_releve)        -- Contrainte composite interdisant d'enregistrer deux fois un relevé pour la même ville au même instant
);
