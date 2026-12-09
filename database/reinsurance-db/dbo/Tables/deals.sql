-- Generated from backend/app/models.py by `make sql-project`. Do not edit by hand.
CREATE TABLE dbo.deals (
	id UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
	number INTEGER NOT NULL IDENTITY,
	source NVARCHAR(10) NOT NULL DEFAULT 'manual',
	name NVARCHAR(max) NOT NULL,
	broker NVARCHAR(160) NULL,
	underwriting_year INTEGER NULL,
	inception DATE NULL,
	expiry DATE NULL,
	quote_deadline DATE NULL,
	pricing_due_date DATE NULL,
	multi_year BIT NOT NULL DEFAULT 0,
	cedent NVARCHAR(160) NOT NULL DEFAULT '',
	cedents NVARCHAR(max) NOT NULL DEFAULT '[]',
	countries NVARCHAR(max) NOT NULL DEFAULT '[]',
	line_of_business NVARCHAR(40) NULL,
	lines NVARCHAR(max) NOT NULL DEFAULT '[]',
	business_type NVARCHAR(12) NOT NULL DEFAULT 'treaty',
	new_business BIT NOT NULL DEFAULT 1,
	retro BIT NOT NULL DEFAULT 0,
	submission_text NVARCHAR(max) NOT NULL DEFAULT '',
	renewal_of UNIQUEIDENTIFIER NULL,
	status NVARCHAR(24) NOT NULL DEFAULT 'received',
	underwriter NVARCHAR(120) NULL,
	created_by NVARCHAR(120) NOT NULL,
	gate_result NVARCHAR(max) NULL,
	triage_required BIT NULL,
	cuo_decision NVARCHAR(30) NULL,
	cuo_conditions NVARCHAR(max) NULL,
	cuo_notes NVARCHAR(max) NULL,
	decided_by NVARCHAR(120) NULL,
	decided_at DATETIMEOFFSET NULL,
	decline_reason NVARCHAR(max) NULL,
	submitted_at DATETIMEOFFSET NULL,
	ready_at DATETIMEOFFSET NULL,
	adhoc_meeting_at DATETIMEOFFSET NULL,
	adhoc_booked_by NVARCHAR(120) NULL,
	referral_result NVARCHAR(max) NULL,
	referral_cuo BIT NULL,
	referral_voluntary BIT NOT NULL DEFAULT 0,
	referral_decision NVARCHAR(12) NULL,
	referral_decided_by NVARCHAR(120) NULL,
	referral_decided_at DATETIMEOFFSET NULL,
	referral_notes NVARCHAR(max) NULL,
	referral_round INTEGER NOT NULL DEFAULT 0,
	quoted_at DATETIMEOFFSET NULL,
	quote_note NVARCHAR(max) NULL,
	fot_received_at DATETIMEOFFSET NULL,
	fot_note NVARCHAR(max) NULL,
	offer_deadline DATE NULL,
	fot_repricing_referral BIT NULL,
	written_at DATETIMEOFFSET NULL,
	write_note NVARCHAR(max) NULL,
	response_at DATETIMEOFFSET NULL,
	sap_exported_at DATETIMEOFFSET NULL,
	sap_registered_at DATETIMEOFFSET NULL,
	sap_registered_by NVARCHAR(120) NULL,
	identity_embedding VECTOR(1536) NULL,
	content_embedding VECTOR(1536) NULL,
	embedded_hash NVARCHAR(64) NULL,
	briefing NVARCHAR(max) NULL,
	briefing_at DATETIMEOFFSET NULL,
	briefing_model NVARCHAR(80) NULL,
	priority_score FLOAT NULL,
	priority_factors NVARCHAR(max) NOT NULL DEFAULT '[]',
	priority_on DATE NULL,
	activity NVARCHAR(max) NOT NULL DEFAULT '[]',
	created_at DATETIMEOFFSET NOT NULL DEFAULT sysdatetimeoffset(),
	updated_at DATETIMEOFFSET NOT NULL DEFAULT sysdatetimeoffset(),
	CONSTRAINT [PK_deals] PRIMARY KEY (id),
	CONSTRAINT [UQ_deals_number] UNIQUE (number),
	CONSTRAINT [FK_deals_renewal_of] FOREIGN KEY(renewal_of) REFERENCES dbo.deals (id)
)

GO

CREATE INDEX [IX_deals_cedent] ON dbo.deals (cedent)

GO

CREATE INDEX [IX_deals_priority_score] ON dbo.deals (priority_score)

GO

CREATE INDEX [IX_deals_source] ON dbo.deals (source)

GO

CREATE INDEX [IX_deals_status] ON dbo.deals (status)

GO

CREATE INDEX [IX_deals_underwriter] ON dbo.deals (underwriter);
