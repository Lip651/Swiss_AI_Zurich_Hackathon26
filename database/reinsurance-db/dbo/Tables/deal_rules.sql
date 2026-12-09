-- Generated from backend/app/models.py by `make sql-project`. Do not edit by hand.
CREATE TABLE dbo.deal_rules (
	id INTEGER NOT NULL,
	version INTEGER NOT NULL DEFAULT 1,
	rules NVARCHAR(max) NOT NULL,
	updated_by NVARCHAR(120) NULL,
	updated_at DATETIMEOFFSET NOT NULL DEFAULT sysdatetimeoffset(),
	CONSTRAINT [PK_deal_rules] PRIMARY KEY (id)
);
