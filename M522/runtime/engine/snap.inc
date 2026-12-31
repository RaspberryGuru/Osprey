snapControls {nSmoothPatch 4; tolerance 1.5; nSolveIter 30; nRelaxIter 5; nFeatureSnapIter 0;}
addLayersControls { relativeSizes true; layers {body {nSurfaceLayers 4;}} expansionRatio 1.15; finalLayerThickness 0.38; minThickness 0.19; featureAngle 55; nRelaxIter 4; nSmoothSurfaceNormals 1; nSmoothNormals 3; nSmoothThickness 10; maxFaceThicknessRatio 0.42; maxThicknessToMedialRatio 0.28; minMedialAxisAngle 90; nBufferCellsNoExtrude 1; nLayerIter 30; nGrow 0; }
meshQualityControls {
#includeEtc "caseDicts/mesh/generation/meshQualityDict.cfg"
minDeterminant 0.002; minFaceWeight 0.06; maxBoundarySkewness 3.1; maxInternalSkewness 3.1;
}
debug 0; mergeTolerance 1e-6;
