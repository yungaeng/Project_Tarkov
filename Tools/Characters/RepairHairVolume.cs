// Reconstruct a closed isosurface from the existing four-view occupancy data.
// Read-only source volume; writes a binary PLY and a topology audit in workspace.
using System;
using System.IO;
using System.IO.Compression;
using System.Text;
using System.Text.RegularExpressions;
using System.Collections.Generic;
using System.Globalization;

public static class RepairHairVolume {
    // Consecutive grid indices make the default UInt64 xor hash pathological
    // for endpoint-pair keys. Mix all bits before bucketing either edge map.
    sealed class EdgeHash : IEqualityComparer<ulong> {
        public bool Equals(ulong a,ulong b){return a==b;}
        public int GetHashCode(ulong value){unchecked{value^=value>>30;value*=0xbf58476d1ce4e5b9UL;value^=value>>27;value*=0x94d049bb133111ebUL;value^=value>>31;return (int)(value^(value>>32));}}
    }
    struct P { public float X,Y,Z; public P(float x,float y,float z){X=x;Y=y;Z=z;} }
    struct T { public int A,B,C; public T(int a,int b,int c){A=a;B=b;C=c;} }
    class Npy { public byte[] Bytes; public int Start; public int[] Shape; }
    static Npy Read(ZipArchive zip,string name) {
        var entry=zip.GetEntry(name); if(entry==null)throw new Exception("Missing "+name);
        byte[] a; using(var s=entry.Open())using(var m=new MemoryStream()){s.CopyTo(m);a=m.ToArray();}
        int version=a[6], n=version==1?BitConverter.ToUInt16(a,8):BitConverter.ToInt32(a,8);
        int prefix=version==1?10:12;
        string header=Encoding.ASCII.GetString(a,prefix,n);
        if(!header.Contains("False"))throw new Exception("Fortran layout unsupported: "+name);
        var match=Regex.Match(header,@"'shape'\s*:\s*\(([^)]*)\)");
        var dims=new List<int>(); foreach(string d in match.Groups[1].Value.Split(',')){int value;if(int.TryParse(d.Trim(),out value))dims.Add(value);}
        return new Npy{Bytes=a,Start=prefix+n,Shape=dims.ToArray()};
    }
    static double[] Doubles(Npy n){int count=n.Shape[0];var r=new double[count];for(int i=0;i<count;i++)r[i]=BitConverter.ToDouble(n.Bytes,n.Start+8*i);return r;}
    static ulong Key(int a,int b){uint x=(uint)Math.Min(a,b),y=(uint)Math.Max(a,b);return ((ulong)x<<32)|y;}
    public static string Run(string input,string ply,string audit) {
        Npy occupancy;double[] xs,ys,zs;
        using(var zip=ZipFile.OpenRead(input)){occupancy=Read(zip,"occupancy.npy");xs=Doubles(Read(zip,"x.npy"));ys=Doubles(Read(zip,"y.npy"));zs=Doubles(Read(zip,"z.npy"));}
        int nz=occupancy.Shape[0],ny=occupancy.Shape[1],nx=occupancy.Shape[2],layer=nx*ny;
        Console.WriteLine("GRID_READY "+nx+" "+ny+" "+nz);
        if(xs.Length!=nx||ys.Length!=ny||zs.Length!=nz)throw new Exception("Grid dimensions mismatch");
        var vertices=new List<P>();var faces=new List<T>();var edgeVertex=new Dictionary<ulong,int>(new EdgeHash());
        int[,] tetra={{0,5,1,6},{0,1,2,6},{0,2,3,6},{0,3,7,6},{0,7,4,6},{0,4,5,6}};
        int[] offsets={0,1,1+nx,nx,layer,layer+1,layer+1+nx,layer+nx};
        int[] ids=new int[8];bool[] inside=new bool[8];int[] ins=new int[4],outs=new int[4];
        Func<int,P> point=id=>{int z=id/layer,r=id-z*layer,y=r/nx,x=r-y*nx;return new P((float)xs[x],(float)ys[y],(float)zs[z]);};
        Func<int,int,int> intersection=(a,b)=>{
            ulong key=Key(a,b);int index;if(edgeVertex.TryGetValue(key,out index))return index;
            P p=point(a),q=point(b);index=vertices.Count;vertices.Add(new P((p.X+q.X)*.5f,(p.Y+q.Y)*.5f,(p.Z+q.Z)*.5f));edgeVertex.Add(key,index);return index;
        };
        Action<int,int,int,P> triangle=(a,b,c,outward)=>{
            P p=vertices[a],q=vertices[b],r=vertices[c];
            double ux=q.X-p.X,uy=q.Y-p.Y,uz=q.Z-p.Z,vx=r.X-p.X,vy=r.Y-p.Y,vz=r.Z-p.Z;
            double dot=(uy*vz-uz*vy)*outward.X+(uz*vx-ux*vz)*outward.Y+(ux*vy-uy*vx)*outward.Z;
            faces.Add(dot>=0?new T(a,b,c):new T(a,c,b));
        };
        long cutCubes=0;
        for(int z=0;z<nz-1;z++){if(z%30==0)Console.WriteLine("SURFACE_SLICE "+z+" / "+nz+" faces="+faces.Count);for(int y=0;y<ny-1;y++)for(int x=0;x<nx-1;x++) {
            int origin=(z*ny+y)*nx+x,total=0;
            for(int k=0;k<8;k++){ids[k]=origin+offsets[k];inside[k]=occupancy.Bytes[occupancy.Start+ids[k]]!=0;if(inside[k])total++;}
            if(total==0||total==8)continue;cutCubes++;
            for(int ti=0;ti<6;ti++) {
                int ni=0,no=0;P ci=new P(),co=new P();
                for(int j=0;j<4;j++){int k=tetra[ti,j],id=ids[k];P p=point(id);if(inside[k]){ins[ni++]=id;ci.X+=p.X;ci.Y+=p.Y;ci.Z+=p.Z;}else{outs[no++]=id;co.X+=p.X;co.Y+=p.Y;co.Z+=p.Z;}}
                if(ni==0||ni==4)continue;
                P outward=new P(co.X/no-ci.X/ni,co.Y/no-ci.Y/ni,co.Z/no-ci.Z/ni);
                if(ni==1){triangle(intersection(ins[0],outs[0]),intersection(ins[0],outs[1]),intersection(ins[0],outs[2]),outward);}
                else if(ni==3){triangle(intersection(outs[0],ins[0]),intersection(outs[0],ins[1]),intersection(outs[0],ins[2]),outward);}
                else{int ac=intersection(ins[0],outs[0]),ad=intersection(ins[0],outs[1]),bc=intersection(ins[1],outs[0]),bd=intersection(ins[1],outs[1]);triangle(ac,ad,bd,outward);triangle(ac,bd,bc,outward);}
            }
        }}
        Console.WriteLine("SURFACE_READY vertices="+vertices.Count+" faces="+faces.Count);
        // Inspect every edge; a binary tetrahedral level set must be closed.
        var counts=new Dictionary<ulong,int>(new EdgeHash());Action<int,int> count=(a,b)=>{ulong k=Key(a,b);int n;counts.TryGetValue(k,out n);counts[k]=n+1;};
        foreach(T f in faces){count(f.A,f.B);count(f.B,f.C);count(f.C,f.A);}
        int boundary=0,nonmanifold=0;foreach(int n in counts.Values){if(n==1)boundary++;if(n!=2)nonmanifold++;}
        if(nonmanifold!=0)throw new Exception("Surface failed closed edge check: "+nonmanifold);
        Directory.CreateDirectory(Path.GetDirectoryName(ply));
        using(var stream=File.Create(ply))using(var writer=new BinaryWriter(stream)) {
            string header="ply\nformat binary_little_endian 1.0\ncomment immutable four-view silhouette occupancy isosurface\nelement vertex "+vertices.Count+"\nproperty float x\nproperty float y\nproperty float z\nelement face "+faces.Count+"\nproperty list uchar int vertex_indices\nend_header\n";
            writer.Write(Encoding.ASCII.GetBytes(header));foreach(P p in vertices){writer.Write(p.X);writer.Write(p.Y);writer.Write(p.Z);}foreach(T f in faces){writer.Write((byte)3);writer.Write(f.A);writer.Write(f.B);writer.Write(f.C);}
        }
        string json="{\n  \"method\": \"Consistent six-tetrahedra isosurface of unchanged four-view occupancy\",\n  \"source_volume\": \""+input.Replace("\\","\\\\")+"\",\n  \"vertices\": "+vertices.Count+",\n  \"triangles\": "+faces.Count+",\n  \"cut_cubes\": "+cutCubes+",\n  \"boundary_edges\": "+boundary+",\n  \"nonmanifold_edges\": "+nonmanifold+",\n  \"blender_render_verified\": false,\n  \"status\": \"Topology checked offline; Blender reduction and blueprint render review still required\"\n}";
        File.WriteAllText(audit,json,Encoding.UTF8);return json;
    }
}
