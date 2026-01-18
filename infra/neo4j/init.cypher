// ═══════════════════════════════════════════════════════════════════════════
// Initialisation du schéma Neo4j
// ═══════════════════════════════════════════════════════════════════════════

// Contraintes d'unicité
CREATE CONSTRAINT drug_id_unique IF NOT EXISTS
FOR (d:Drug) REQUIRE d.drug_id IS UNIQUE;

CREATE CONSTRAINT disease_name_unique IF NOT EXISTS
FOR (dis:Disease) REQUIRE dis.name IS UNIQUE;

CREATE CONSTRAINT condition_name_unique IF NOT EXISTS
FOR (c:Condition) REQUIRE c.name IS UNIQUE;

// Index pour la recherche
CREATE INDEX drug_name_index IF NOT EXISTS
FOR (d:Drug) ON (d.name);

CREATE INDEX drug_substances_index IF NOT EXISTS
FOR (d:Drug) ON (d.substances);

CREATE INDEX disease_name_index IF NOT EXISTS
FOR (dis:Disease) ON (dis.name);

CREATE INDEX condition_name_index IF NOT EXISTS
FOR (c:Condition) ON (c.name);
