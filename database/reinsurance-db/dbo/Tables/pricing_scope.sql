-- Generated from backend/app/models.py by `make sql-project`. Do not edit by hand.
CREATE TABLE dbo.pricing_scope (
	id UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
	pricing_id UNIQUEIDENTIFIER NOT NULL,
	contract_id UNIQUEIDENTIFIER NOT NULL,
	CONSTRAINT [PK_pricing_scope] PRIMARY KEY (id),
	CONSTRAINT [FK_pricing_scope_pricing_id] FOREIGN KEY(pricing_id) REFERENCES dbo.pricings (id) ON DELETE CASCADE,
	CONSTRAINT [FK_pricing_scope_contract_id] FOREIGN KEY(contract_id) REFERENCES dbo.deal_contracts (id)
)

GO

CREATE INDEX [IX_pricing_scope_contract_id] ON dbo.pricing_scope (contract_id)

GO

CREATE INDEX [IX_pricing_scope_pricing_id] ON dbo.pricing_scope (pricing_id);
