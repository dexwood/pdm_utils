# MySQL script to downgrade the database schema from version 11 to 10.
DROP TABLE `gene_transmembrane`;
ALTER TABLE `gene` DROP COLUMN `MembraneStatus`;
UPDATE `version` SET `SchemaVersion` = 10;

### DATA_LOSS_SUMMARY
# LOST_TABLE:gene_transmembrane
# LOST_COLUMN:gene.MembraneStatus
