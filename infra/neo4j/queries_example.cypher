// ═══════════════════════════════════════════════════════════════════════════
// Requêtes Cypher d'exemple pour le graphe de médicaments
// ═══════════════════════════════════════════════════════════════════════════

// ─────────────────────────────────────────────────────────────────────────────
// 1. Trouver tous les médicaments traitant une pathologie donnée
// ─────────────────────────────────────────────────────────────────────────────
MATCH (d:Drug)-[:TREATS]->(dis:Disease)
WHERE toLower(dis.name) CONTAINS 'hypertension'
   OR toLower(dis.full_text) CONTAINS 'hypertension'
RETURN d.name AS medication, d.substances AS substances, dis.name AS indication
LIMIT 20;

// ─────────────────────────────────────────────────────────────────────────────
// 2. Trouver les médicaments NON contre-indiqués pour un patient enceinte
// ─────────────────────────────────────────────────────────────────────────────
MATCH (d:Drug)
WHERE NOT EXISTS {
    MATCH (d)-[:CONTRAINDICATED_FOR]->(c:Condition)
    WHERE toLower(c.name) CONTAINS 'grossesse'
}
RETURN d.name AS medication, d.substances AS substances
LIMIT 20;

// ─────────────────────────────────────────────────────────────────────────────
// 3. Trouver les médicaments compatibles avec un profil patient complexe
//    (pas de grossesse, pas d'insuffisance rénale, pas d'allergie pénicilline)
// ─────────────────────────────────────────────────────────────────────────────
MATCH (d:Drug)
WHERE NOT EXISTS {
    MATCH (d)-[:CONTRAINDICATED_FOR]->(c:Condition)
    WHERE c.name IN ['grossesse', 'Grossesse', 'insuffisance rénale', 'Insuffisance rénale', 'Pénicilline', 'pénicilline']
}
RETURN d.name AS medication, d.substances AS substances, d.forme AS forme
LIMIT 20;

// ─────────────────────────────────────────────────────────────────────────────
// 4. Lister toutes les contre-indications d'un médicament
// ─────────────────────────────────────────────────────────────────────────────
MATCH (d:Drug {name: 'Paracétamol 1000mg'})-[:CONTRAINDICATED_FOR]->(c:Condition)
RETURN d.name AS medication, collect(c.name) AS contraindications;

// ─────────────────────────────────────────────────────────────────────────────
// 5. Trouver les médicaments par substance active (DCI)
// ─────────────────────────────────────────────────────────────────────────────
MATCH (d:Drug)
WHERE any(s IN d.substances WHERE toLower(s) CONTAINS 'paracétamol')
RETURN d.name AS medication, d.substances AS dci, d.forme AS forme
LIMIT 10;

// ─────────────────────────────────────────────────────────────────────────────
// 6. Statistiques du graphe
// ─────────────────────────────────────────────────────────────────────────────
// Nombre de nœuds par type
CALL db.labels() YIELD label
CALL apoc.cypher.run('MATCH (n:`' + label + '`) RETURN count(n) as count', {})
YIELD value
RETURN label, value.count as count
ORDER BY value.count DESC;

// Nombre de relations par type
CALL db.relationshipTypes() YIELD relationshipType as type
CALL apoc.cypher.run('MATCH ()-[r:`' + type + '`]->() RETURN count(r) as count', {})
YIELD value
RETURN type, value.count as count
ORDER BY value.count DESC;

// ─────────────────────────────────────────────────────────────────────────────
// 7. Trouver les conditions les plus fréquentes (CI les plus courantes)
// ─────────────────────────────────────────────────────────────────────────────
MATCH (d:Drug)-[:CONTRAINDICATED_FOR]->(c:Condition)
WITH c.name AS condition, count(d) AS drug_count
RETURN condition, drug_count
ORDER BY drug_count DESC
LIMIT 20;

// ─────────────────────────────────────────────────────────────────────────────
// 8. Médicaments avec le plus de contre-indications
// ─────────────────────────────────────────────────────────────────────────────
MATCH (d:Drug)-[:CONTRAINDICATED_FOR]->(c:Condition)
WITH d.name AS medication, count(c) AS ci_count, collect(c.name) AS conditions
RETURN medication, ci_count, conditions
ORDER BY ci_count DESC
LIMIT 10;
