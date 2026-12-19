-- Some DCS seasons report Mahaweli H and Udawalawe separately, so district totals are not comparable across seasons.
ALTER TABLE agri.crop_stats ADD COLUMN IF NOT EXISTS coverage_note text;
ALTER TABLE agri.crop_stats ADD COLUMN IF NOT EXISTS nett_harvested_ha numeric;
