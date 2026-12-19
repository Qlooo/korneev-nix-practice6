{ pkgs ? import <nixpkgs> {} }:

pkgs.mkShell {
  packages = [
    (pkgs.python312.withPackages (ps: with ps; [
      flask
      waitress
      psycopg2
    ]))
    pkgs.nginx
    pkgs.postgresql_16
  ];
}