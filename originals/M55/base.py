import sys,pathlib,shutil,math
from pathlib import Path
tag=sys.argv[1];N=int(sys.argv[2]);alpha=float(sys.argv[3]) if len(sys.argv)>3 else 6
D=Path(tag+str(N));(D/'constant/triSurface').mkdir(exist_ok=True,parents=True)
shutil.copyfile(tag+'.stl',D/'constant/triSurface/body.stl')
def write(file,s,cl='dictionary'):
 p=D/file;p.parent.mkdir(exist_ok=True)
 p.write_text('FoamFile\n{ version 2.0; format ascii; class '+cl+'; object '+p.name+'; }\n'+s+'\n')
co=math.cos(math.radians(alpha));si=math.sin(math.radians(alpha))
write('system/controlDict',f'''application simpleFoam;
startFrom latestTime; startTime 0; stopAt endTime; endTime 160; deltaT 1;
writeControl timeStep; writeInterval 80; purgeWrite 2; writeFormat binary; writePrecision 9; runTimeModifiable false;
functions
{{
loads
{{
type forceCoeffs; libs ("libforces.so"); patches (body); rho rhoInf; rhoInf 1.204;
CofR (0.079 0 -0.052); dragDir ({co} 0 {si}); liftDir ({-si} 0 {co}); pitchAxis (0 1 0);
magUInf 14; lRef 0.226815; Aref 0.2025; writeControl timeStep; writeInterval 1;
}}
}}''')
write('system/blockMeshDict','''scale 1;
vertices ((-3 0 -3)(6 0 -3)(6 3 -3)(-3 3 -3)(-3 0 3)(6 0 3)(6 3 3)(-3 3 3));
blocks (hex (0 1 2 3 4 5 6 7) (%d %d %d) simpleGrading (1 1 1)); edges ();
boundary (
far {type patch; faces ((0 4 7 3)(0 3 2 1)(4 5 6 7)(3 7 6 2));}
outlet {type patch; faces ((1 2 6 5));}
mid {type symmetry; faces ((0 1 5 4));}
);'''%(3*N,N,2*N))
write('system/snappyHexMeshDict','''castellatedMesh true; snap true; addLayers true;
geometry {body.stl {type triSurfaceMesh; name body;}
tail {type searchableBox; min (0.738 -0.02 -0.032); max (0.861 0.324 -0.004);}
wake {type searchableBox; min (0.855 -0.02 -0.048); max (1.14 0.345 0.055);}
feed {type searchableBox; min (0.22 -0.02 -0.060); max (0.75 0.345 0.075);}
}
castellatedMeshControls {
maxLocalCells 2000000; maxGlobalCells 3000000; minRefinementCells 0; nCellsBetweenLevels 3; features ();
refinementSurfaces {body {level (5 5); patchInfo {type wall;}}}
resolveFeatureAngle 35; refinementRegions {
tail {mode inside; levels ((1e15 7));}
wake {mode inside; levels ((1e15 5));}
feed {mode inside; levels ((1e15 4));}
} locationInMesh (-1.13 0.217 0.115); allowFreeStandingZoneFaces true;
}
snapControls {nSmoothPatch 4; tolerance 1.5; nSolveIter 30; nRelaxIter 5; nFeatureSnapIter 0;}
addLayersControls { relativeSizes true; layers {body {nSurfaceLayers 5;}} expansionRatio 1.20; finalLayerThickness 0.4; minThickness 0.12; featureAngle 70; nRelaxIter 4; nSmoothSurfaceNormals 1; nSmoothNormals 3; nSmoothThickness 10; maxFaceThicknessRatio 0.5; maxThicknessToMedialRatio 0.35; minMedialAxisAngle 90; nBufferCellsNoExtrude 0; nLayerIter 25; nGrow 0; }
meshQualityControls {
#includeEtc "caseDicts/mesh/generation/meshQualityDict.cfg"
maxBoundarySkewness 3.5; maxInternalSkewness 3.5;
}
debug 0; mergeTolerance 1e-6;''')
write('system/fvSchemes','''ddtSchemes {default steadyState;}
gradSchemes {default cellLimited Gauss linear 1;}
divSchemes {default none; div(phi,U) bounded Gauss upwind; div(phi,k) bounded Gauss upwind; div(phi,omega) bounded Gauss upwind; div((nuEff*dev2(T(grad(U))))) Gauss linear;}
laplacianSchemes {default Gauss linear limited 0.5;}
interpolationSchemes {default linear;}
snGradSchemes {default limited 0.5;}
wallDist {method meshWave;}''')
write('system/fvSolution','''solvers {
 p {solver GAMG; tolerance 1e-7; relTol 0.1; smoother GaussSeidel;}
 "(U|k|omega)" {solver smoothSolver; smoother symGaussSeidel; tolerance 1e-8; relTol 0.1;}
}
SIMPLE {nNonOrthogonalCorrectors 0;}
relaxationFactors {fields {p 0.3;} equations {U 0.7; k 0.6; omega 0.6;}}''')
write('constant/transportProperties','transportModel Newtonian; nu [0 2 -1 0 0 0 0] 1.51e-5;')
write('constant/turbulenceProperties','simulationType RAS; RAS {RASModel kOmegaSST; turbulence on; printCoeffs on;}')
for name,dim,val,bc in [('U','1 -1',f'({14*co} 0 {14*si})','noSlip'),('p','2 -2','0','zeroGradient'),('k','2 -2','0.0294','kqRWallFunction'),('omega','0 -1','15.65','omegaWallFunction'),('nut','2 -1','0','nutkWallFunction')]:
 fixed='fixedValue; value uniform '+val+';'
 far='zeroGradient;' if name=='p' else fixed
 out=fixed if name=='p' else 'zeroGradient;'
 if name=='nut':far=out='calculated; value uniform 0;'
 wall=bc+';'+(' value uniform '+val+';' if name not in ('U','p') else '')
 write('0/'+name,f'''dimensions [0 {dim} 0 0 0 0]; internalField uniform {val};
boundaryField {{far {{type {far}}} outlet {{type {out}}} mid {{type symmetry;}} body {{type {wall}}}}}''','volVectorField' if name=='U' else 'volScalarField')

if tag.endswith('L'):
 # Increase local refinement by one level around the wing/pod intersection.
 f=D/'system/snappyHexMeshDict'
 f.write_text(f.read_text().replace('tail {type','root {type searchableBox; min (-0.235 0.041 -0.092); max (0.378 0.139 0.033);}\ntail {type').replace('tail {mode','root {mode inside; levels ((1e15 6));}\ntail {mode'))
