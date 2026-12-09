-- Generated from backend/app/models.py by `make sql-project`. Do not edit by hand.
CREATE TABLE dbo.pricings (
	id UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
	number INTEGER NOT NULL IDENTITY,
	source NVARCHAR(10) NOT NULL DEFAULT 'live',
	deal_id UNIQUEIDENTIFIER NULL,
	contract_id UNIQUEIDENTIFIER NULL,
	part NVARCHAR(80) NULL,
	previous_id UNIQUEIDENTIFIER NULL,
	also_previous NVARCHAR(max) NOT NULL DEFAULT '[]',
	previous_match NVARCHAR(10) NULL,
	previous_similarity FLOAT NULL,
	embedding VECTOR(1536) NULL,
	embedded_hash NVARCHAR(64) NULL,
	cedent NVARCHAR(160) NOT NULL,
	programme NVARCHAR(max) NOT NULL,
	line_of_business NVARCHAR(40) NULL,
	lines NVARCHAR(max) NOT NULL DEFAULT '[]',
	countries NVARCHAR(max) NOT NULL DEFAULT '[]',
	cedent_country NVARCHAR(2) NULL,
	structure NVARCHAR(20) NOT NULL,
	layer INTEGER NOT NULL DEFAULT 1,
	underwriting_year INTEGER NULL,
	new_business BIT NOT NULL DEFAULT 0,
	premium_share_eur FLOAT NOT NULL DEFAULT 0,
	limit_share_eur FLOAT NOT NULL DEFAULT 0,
	underwriter NVARCHAR(120) NULL,
	status NVARCHAR(12) NOT NULL DEFAULT 'to_assign',
	round INTEGER NOT NULL DEFAULT 1,
	boost NVARCHAR(8) NULL,
	repricing_reason NVARCHAR(max) NULL,
	rounds NVARCHAR(max) NOT NULL DEFAULT '[]',
	suggested_type NVARCHAR(14) NULL,
	pricing_type NVARCHAR(14) NULL,
	first_actuary NVARCHAR(120) NULL,
	reviewer NVARCHAR(120) NULL,
	first_status NVARCHAR(16) NOT NULL DEFAULT 'not_started',
	review_status NVARCHAR(10) NULL,
	assigned_by NVARCHAR(120) NULL,
	assigned_at DATETIMEOFFSET NULL,
	first_started_at DATETIMEOFFSET NULL,
	handed_over_at DATETIMEOFFSET NULL,
	first_done_at DATETIMEOFFSET NULL,
	review_started_at DATETIMEOFFSET NULL,
	review_done_at DATETIMEOFFSET NULL,
	completed_at DATETIMEOFFSET NULL,
	due_date DATE NULL,
	quote_deadline DATE NULL,
	priority_score FLOAT NULL,
	priority_factors NVARCHAR(max) NOT NULL DEFAULT '[]',
	priority_on DATE NULL,
	activity NVARCHAR(max) NOT NULL DEFAULT '[]',
	created_at DATETIMEOFFSET NOT NULL DEFAULT sysdatetimeoffset(),
	updated_at DATETIMEOFFSET NOT NULL DEFAULT sysdatetimeoffset(),
	CONSTRAINT [PK_pricings] PRIMARY KEY (id),
	CONSTRAINT [UQ_pricings_number] UNIQUE (number),
	CONSTRAINT [FK_pricings_deal_id] FOREIGN KEY(deal_id) REFERENCES dbo.deals (id) ON DELETE CASCADE,
	CONSTRAINT [FK_pricings_contract_id] FOREIGN KEY(contract_id) REFERENCES dbo.deal_contracts (id),
	CONSTRAINT [FK_pricings_previous_id] FOREIGN KEY(previous_id) REFERENCES dbo.pricings (id)
)

GO

CREATE INDEX [IX_pricings_cedent] ON dbo.pricings (cedent)

GO

CREATE INDEX [IX_pricings_cedent_country] ON dbo.pricings (cedent_country)

GO

CREATE INDEX [IX_pricings_contract_id] ON dbo.pricings (contract_id)

GO

CREATE INDEX [IX_pricings_deal_id] ON dbo.pricings (deal_id)

GO

CREATE INDEX [IX_pricings_first_actuary] ON dbo.pricings (first_actuary)

GO

CREATE INDEX [IX_pricings_line_of_business] ON dbo.pricings (line_of_business)

GO

CREATE INDEX [IX_pricings_priority_score] ON dbo.pricings (priority_score)

GO

CREATE INDEX [IX_pricings_reviewer] ON dbo.pricings (reviewer)

GO

CREATE INDEX [IX_pricings_source] ON dbo.pricings (source)

GO

CREATE INDEX [IX_pricings_status] ON dbo.pricings (status)

GO

CREATE INDEX [IX_pricings_underwriter] ON dbo.pricings (underwriter);
