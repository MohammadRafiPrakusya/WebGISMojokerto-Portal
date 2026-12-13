@echo off
REM Skrip Peluncur GeoServer Lokal (Port 8080) - Proyek IIG Kota Mojokerto
set "JAVA_HOME=D:\Tools\jre17\jdk-17.0.21.1+2-jre"
set "GEOSERVER_HOME=D:\Tools\geoserver"
set "GEOSERVER_DATA_DIR=D:\Tools\geoserver\data_dir"
set "JAVA_OPTS=-Xms512m -Xmx1536m"

echo Menjalankan GeoServer pada http://localhost:8080/geoserver ...
call "%GEOSERVER_HOME%\bin\startup.bat"
