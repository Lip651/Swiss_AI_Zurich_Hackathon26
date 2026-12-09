-- Generated from backend/app/models.py by `make sql-project`. Do not edit by hand.
CREATE TABLE dbo.deal_contracts (
	id UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
	program_id UNIQUEIDENTIFIER NOT NULL,
	position INTEGER NOT NULL DEFAULT 1,
	cedent NVARCHAR(160) NOT NULL,
	sap_number NVARCHAR(40) NULL,
	structure NVARCHAR(20) NOT NULL,
	currency NVARCHAR(3) NOT NULL,
	countries NVARCHAR(max) NOT NULL DEFAULT '[]',
	commission_pct FLOAT NULL,
	profit_commission_pct FLOAT NULL,
	unlimited_reinstatements BIT NOT NULL DEFAULT 0,
	deviations NVARCHAR(max) NULL,
	CONSTRAINT [PK_deal_contracts] PRIMARY KEY (id),
	CONSTRAINT [FK_deal_contracts_program_id] FOREIGN KEY(program_id) REFERENCES dbo.deal_programs (id) ON DELETE CASCADE
)

GO

CREATE INDEX [IX_deal_contracts_cedent] ON dbo.deal_contracts (cedent)

GO

CREATE INDEX [IX_deal_contracts_program_id] ON dbo.deal_contracts (program_id)

GO

CREATE INDEX [IX_deal_contracts_sap_number] ON dbo.deal_contracts (sap_number);
