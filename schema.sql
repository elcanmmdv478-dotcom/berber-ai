CREATE TABLE xidmet (
  kod text PRIMARY KEY,
  ad text NOT NULL,
  qiymet numeric NOT NULL,
  deqiqe int NOT NULL
);

CREATE TABLE is_gunu (
  gun int PRIMARY KEY,
  isleyir boolean NOT NULL,
  acilis time NOT NULL,
  baglanis time NOT NULL,
  nahar_bas time,
  nahar_son time
);

CREATE TABLE rezerv (
  id serial PRIMARY KEY,
  ad text NOT NULL,
  telefon text NOT NULL,
  xidmet_kod text NOT NULL REFERENCES xidmet(kod),
  baslama timestamp NOT NULL,
  bitme timestamp NOT NULL,
  qeyd text,
  status text NOT NULL DEFAULT 'aktiv',
  gorulub boolean NOT NULL DEFAULT false,
  xatirladilib boolean NOT NULL DEFAULT false,
  CHECK (bitme > baslama),
  EXCLUDE USING gist (tsrange(baslama, bitme + interval '10 minutes') WITH &&) WHERE (status = 'aktiv')
);

INSERT INTO xidmet VALUES ('sac', 'Saç', 10, 40), ('saqqal', 'Saqqal', 7, 30), ('ikisi', 'Saç + saqqal', 15, 60);

INSERT INTO is_gunu SELECT g, g <> 1, TIME '09:00', TIME '23:00', TIME '14:00', TIME '15:00' FROM generate_series(1, 7) AS g;