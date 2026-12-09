-- Generated from backend/app/models.py by `make sql-project`. Do not edit by hand.
CREATE TABLE dbo.cedents (
	name NVARCHAR(160) NOT NULL,
	country NVARCHAR(2) NOT NULL,
	tier NVARCHAR(10) NOT NULL DEFAULT 'standard',
	watch_list BIT NOT NULL DEFAULT 0,
	CONSTRAINT [PK_cedents] PRIMARY KEY (name)
);
