<?xml version="1.0" encoding="UTF-8"?>
<StyledLayerDescriptor version="1.0.0"
  xmlns="http://www.opengis.net/sld"
  xmlns:ogc="http://www.opengis.net/ogc">
  <NamedLayer>
    <Name>jaringan_jalan</Name>
    <UserStyle>
      <Title>Jaringan Jalan Kota Mojokerto</Title>
      <FeatureTypeStyle>
        <Rule>
          <Name>Arteri</Name><Title>Jalan Arteri</Title>
          <ogc:Filter><ogc:PropertyIsEqualTo><ogc:PropertyName>kelas_jalan</ogc:PropertyName><ogc:Literal>arteri</ogc:Literal></ogc:PropertyIsEqualTo></ogc:Filter>
          <LineSymbolizer><Stroke><CssParameter name="stroke">#B91C1C</CssParameter><CssParameter name="stroke-width">2.6</CssParameter></Stroke></LineSymbolizer>
        </Rule>
        <Rule>
          <Name>Kolektor</Name><Title>Jalan Kolektor</Title>
          <ogc:Filter><ogc:PropertyIsEqualTo><ogc:PropertyName>kelas_jalan</ogc:PropertyName><ogc:Literal>kolektor</ogc:Literal></ogc:PropertyIsEqualTo></ogc:Filter>
          <LineSymbolizer><Stroke><CssParameter name="stroke">#D97706</CssParameter><CssParameter name="stroke-width">1.9</CssParameter></Stroke></LineSymbolizer>
        </Rule>
        <Rule>
          <Name>Lokal</Name><Title>Jalan Lokal</Title>
          <ogc:Filter><ogc:PropertyIsEqualTo><ogc:PropertyName>kelas_jalan</ogc:PropertyName><ogc:Literal>lokal</ogc:Literal></ogc:PropertyIsEqualTo></ogc:Filter>
          <LineSymbolizer><Stroke><CssParameter name="stroke">#64748B</CssParameter><CssParameter name="stroke-width">1.0</CssParameter></Stroke></LineSymbolizer>
        </Rule>
        <Rule>
          <Name>Lingkungan</Name><Title>Jalan Lingkungan</Title>
          <ogc:Filter><ogc:PropertyIsEqualTo><ogc:PropertyName>kelas_jalan</ogc:PropertyName><ogc:Literal>lingkungan</ogc:Literal></ogc:PropertyIsEqualTo></ogc:Filter>
          <LineSymbolizer><Stroke><CssParameter name="stroke">#CBD5E1</CssParameter><CssParameter name="stroke-width">0.7</CssParameter></Stroke></LineSymbolizer>
        </Rule>
      </FeatureTypeStyle>
    </UserStyle>
  </NamedLayer>
</StyledLayerDescriptor>
