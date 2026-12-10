// Paste into https://code.earthengine.google.com/ after setting up a project.
// Exploratory regional grid: includes adjacent South Africa, not a national boundary.
// Run the four exports from Tasks; save CSV files into data/.
var sites = [];
[-28.8,-29.1,-29.4,-29.7,-30.0].forEach(function(lat,i){
  [28.4,28.7,29.0,29.3].forEach(function(lon,j){
    sites.push(ee.Feature(ee.Geometry.Point([lon,lat]).buffer(3000),
      {site_id:'M'+i+j, latitude:lat, longitude:lon}));
  });
});
var buffers = ee.FeatureCollection(sites);
var dem = ee.Image('NASA/NASADEM_HGT/001').select('elevation');
var terrain = ee.Terrain.products(dem);
var angle = terrain.select('aspect').multiply(Math.PI/180);
var staticBands = dem.rename('elevation_m').addBands(terrain.select('slope').rename('slope_deg'))
  .addBands(angle.sin().rename('aspect_sin')).addBands(angle.cos().rename('aspect_cos'));
var metadata = staticBands.reduceRegions({collection:buffers,reducer:ee.Reducer.mean(),scale:30});
Export.table.toDrive({collection:metadata,description:'maloti_sites',fileFormat:'CSV',
  selectors:['site_id','latitude','longitude','elevation_m','slope_deg','aspect_sin','aspect_cos']});
var col = ee.ImageCollection('MODIS/061/MOD10A1');
// Protocol 1.1.0: snow means NDSI snow cover of at least 40 (NDSI 0.4), as in the Lesotho MODIS study (Wunderle et al. 2016).
// NASA's user guide: "Snow cover always has an NDSI > 0 but not all features with NDSI > 0 are snow."
// The looser NDSI 0.1 label is exported alongside for the pre-registered sensitivity run. Keep both in step with protocol.json.
var NDSI_SNOW_MIN = 40;
var NDSI_SENSITIVITY = 10;
function sample(image){
  image = ee.Image(image);
  var ndsi = image.select('NDSI_Snow_Cover');
  var valid = ndsi.gte(0).and(ndsi.lte(100))
    .and(image.select('NDSI_Snow_Cover_Basic_QA').lte(1))
    .and(image.select('NDSI_Snow_Cover_Algorithm_Flags_QA').bitwiseAnd(1).eq(0));
  // A detection threshold per pixel, not fractional snow cover.
  var snow = ndsi.gte(NDSI_SNOW_MIN).and(valid).unmask(0).rename('snow_pixel_share');
  var loose = ndsi.gte(NDSI_SENSITIVITY).and(valid).unmask(0).rename('snow_pixel_share_ndsi10');
  var bands = valid.unmask(0).rename('valid_fraction').addBands(snow).addBands(loose);
  var date = image.date().format('YYYY-MM-dd');
  return bands.reduceRegions({collection:buffers,reducer:ee.Reducer.mean(),scale:500,
    crs:ndsi.projection(),tileScale:2}).map(function(f){return f.set('date',date).set('ndsi_threshold',NDSI_SNOW_MIN/100);});
}
[2024,2025,2026].forEach(function(y){
  var season = col.filterDate(y+'-05-01',y+'-10-01');
  var rows = ee.FeatureCollection(season.toList(season.size()).map(sample)).flatten();
  Export.table.toDrive({collection:rows,description:'maloti_snow_'+y,fileFormat:'CSV',
    selectors:['site_id','date','valid_fraction','snow_pixel_share','snow_pixel_share_ndsi10','ndsi_threshold']});
});
Map.centerObject(buffers,7); Map.addLayer(buffers,{color:'yellow'},'Exploratory buffers');
