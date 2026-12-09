-- Generated from backend/app/models.py by `make sql-project`. Do not edit by hand.
CREATE TABLE dbo.deal_people (
	email NVARCHAR(120) NOT NULL,
	name NVARCHAR(120) NOT NULL,
	role NVARCHAR(12) NOT NULL,
	countries NVARCHAR(max) NOT NULL DEFAULT '[]',
	meeting_weekday INTEGER NULL,
	meeting_time NVARCHAR(5) NULL,
	is_pricing_lead BIT NOT NULL DEFAULT 0,
	CONSTRAINT [PK_deal_people] PRIMARY KEY (email)
);
