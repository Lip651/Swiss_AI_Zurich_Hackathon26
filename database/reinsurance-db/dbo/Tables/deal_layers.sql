-- Generated from backend/app/models.py by `make sql-project`. Do not edit by hand.
CREATE TABLE dbo.deal_layers (
	id UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
	contract_id UNIQUEIDENTIFIER NOT NULL,
	layer INTEGER NOT NULL DEFAULT 1,
	limit_amount FLOAT NOT NULL,
	retention_amount FLOAT NOT NULL DEFAULT 0,
	premium_amount FLOAT NOT NULL,
	share_pct FLOAT NOT NULL,
	quoted_share FLOAT NULL,
	fot_share FLOAT NULL,
	written_share FLOAT NULL,
	signed_share FLOAT NULL,
	limit_share_eur FLOAT NOT NULL DEFAULT 0,
	premium_share_eur FLOAT NOT NULL DEFAULT 0,
	CONSTRAINT [PK_deal_layers] PRIMARY KEY (id),
	CONSTRAINT [FK_deal_layers_contract_id] FOREIGN KEY(contract_id) REFERENCES dbo.deal_contracts (id) ON DELETE CASCADE
)

GO

CREATE INDEX [IX_deal_layers_contract_id] ON dbo.deal_layers (contract_id);
