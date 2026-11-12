# MySQL script to upgrade the database schema from version 10 to 11.
CREATE TABLE `gene_transmembrane` (
  `ID` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `GeneID` varchar(35) DEFAULT NULL,
  `QueryStart` int(10) unsigned NOT NULL,
  `QueryEnd` int(10) unsigned NOT NULL,
  `Type` enum('signal', 'transmembrane') DEFAULT NULL,
  `Source` enum('deeptmhmm', 'sosui') DEFAULT NULL,
  PRIMARY KEY (`ID`),
  CONSTRAINT `fk_gene_transmembrane_gene`
  FOREIGN KEY (`GeneID`) REFERENCES `gene` (`GeneID`)
  ON DELETE CASCADE
  ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=latin1;
ALTER TABLE `gene` ADD COLUMN `MembraneStatus` tinyint(1) DEFAULT '0' NOT NULL AFTER `PhamID`;
UPDATE `version` SET `SchemaVersion` = 11;
