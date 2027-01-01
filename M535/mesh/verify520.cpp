// Test the indexed surface actually read by OpenFOAM. Input is the restricted
// OBJ written by v1912 surfaceConvert -precision 17 (no normals or textures).
#include <CGAL/Exact_predicates_inexact_constructions_kernel.h>
#include <CGAL/Surface_mesh.h>
#include <CGAL/Polygon_mesh_processing/self_intersections.h>
#include <CGAL/Polygon_mesh_processing/connected_components.h>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <cmath>
using Kernel = CGAL::Exact_predicates_inexact_constructions_kernel;
using Mesh = CGAL::Surface_mesh<Kernel::Point_3>;
namespace PMP = CGAL::Polygon_mesh_processing;
int reject(const char* msg) { std::cerr << msg << '\n'; return 2; }
int main(int argc, char** argv) {
    if (argc != 3) return 1;
    std::ifstream input(argv[1]);
    if (!input) return 1;
    Mesh mesh;
    std::string line, tag, extra;
    while (std::getline(input, line)) {
        std::istringstream in(line);
        if (!(in >> tag) || tag.front() == '#' || tag == "o" || tag == "g") continue;
        if (tag == "v") {
            double x,y,z;
            if (!(in >> x >> y >> z) || (in >> extra) ||
                !std::isfinite(x) || !std::isfinite(y) || !std::isfinite(z))
                return reject("bad vertex");
            mesh.add_vertex({x,y,z});
        } else if (tag == "f") {
            unsigned int a,b,c;
            if (!(in >> a >> b >> c) || (in >> extra) || a==0 || b==0 || c==0 ||
                a>mesh.number_of_vertices() || b>mesh.number_of_vertices() || c>mesh.number_of_vertices())
                return reject("bad triangle");
            Mesh::Vertex_index A(a-1), B(b-1), C(c-1);
            if (CGAL::collinear(mesh.point(A),mesh.point(B),mesh.point(C)))
                return reject("degenerate triangle");
            if (mesh.add_face(A,B,C)==Mesh::null_face()) return reject("inconsistent topology");
        } else return reject("unexpected OBJ record");
    }
    if (!input.eof() || mesh.number_of_faces()==0 || mesh.number_of_faces()!=std::stoul(argv[2]))
        return reject("face count mismatch");
    if (!CGAL::is_valid_polygon_mesh(mesh) || !CGAL::is_closed(mesh)) return reject("invalid/open mesh");
    auto cc = mesh.add_property_map<Mesh::Face_index,std::size_t>("f:cc",0).first;
    if (PMP::connected_components(mesh, cc)!=1) return reject("disconnected surface");
    if (PMP::does_self_intersect(mesh)) return reject("self-intersection");
    std::cout << "CGAL clean " << mesh.number_of_faces() << '\n';
}
