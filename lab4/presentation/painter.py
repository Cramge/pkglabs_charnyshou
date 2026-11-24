import math


class GridPainter:
    def __init__(self, canvas):
        self.canvas = canvas
        self.scale = 18
        self.pan_x = self.pan_y = 0
        self.pixel_colors = {}
        self.ideal_line = None
        self.focus = None

    def screen(self, x, y):
        return self.canvas.winfo_width()/2 + self.pan_x + x*self.scale, self.canvas.winfo_height()/2 + self.pan_y - y*self.scale

    def coordinate(self, x, y):
        return round((x-self.canvas.winfo_width()/2-self.pan_x)/self.scale), round((self.canvas.winfo_height()/2+self.pan_y-y)/self.scale)

    def paint(self, grid):
        c = self.canvas
        c.delete("all")
        width,height = c.winfo_width(),c.winfo_height()
        ox,oy = self.screen(0,0)
        s = self.scale
        x0,x1 = math.floor((-ox)/s)-1, math.ceil((width-ox)/s)+1
        y0,y1 = math.floor((oy-height)/s)-1, math.ceil(oy/s)+1
        for x,y,intensity in grid.pixels():
            px,py = self.screen(x,y)
            if -s <= px <= width+s and -s <= py <= height+s:
                red=round(255*(1-intensity)+39*intensity)
                green=round(255*(1-intensity)+105*intensity)
                blue=round(255*(1-intensity)+176*intensity)
                color=f"#{red:02x}{green:02x}{blue:02x}"
                color=self.pixel_colors.get((x,y),color)
                c.create_rectangle(px-s/2,py-s/2,px+s/2,py+s/2,fill=color,outline="")
        if s >= 5:
            for x in range(x0,x1+1):
                px,_=self.screen(x+0.5,0)
                c.create_line(px,0,px,height,fill="#dce4ee")
            for y in range(y0,y1+1):
                _,py=self.screen(0,y+0.5)
                c.create_line(0,py,width,py,fill="#dce4ee")
        c.create_line(0,oy,width,oy,fill="#698098",width=2,arrow="last")
        c.create_line(ox,height,ox,0,fill="#698098",width=2,arrow="last")
        spacing=max(1,math.ceil(42/s))
        for x in range(x0,x1+1):
            if x % spacing == 0 and x:
                px,_=self.screen(x,0)
                c.create_text(px,min(height-10,max(12,oy+13)),text=str(x),fill="#485b70",font=("Segoe UI",8))
        for y in range(y0,y1+1):
            if y % spacing == 0 and y:
                _,py=self.screen(0,y)
                c.create_text(min(width-18,max(18,ox-15)),py,text=str(y),fill="#485b70",font=("Segoe UI",8))
        c.create_text(min(width-10,max(12,ox-10)),min(height-10,max(12,oy+12)),text="0",fill="#485b70")
        c.create_text(width-14,min(height-14,max(12,oy-14)),text="X",fill="#183153")
        c.create_text(min(width-12,max(12,ox+15)),12,text="Y",fill="#183153")
        if self.ideal_line is not None:
            x0,y0,x1,y1=self.ideal_line
            ax,ay=self.screen(x0,y0)
            bx,by=self.screen(x1,y1)
            c.create_line(ax,ay,bx,by,fill="#aa3c59",dash=(5,4),width=1)
            for label,x,y in (("A",ax,ay),("B",bx,by)):
                c.create_oval(x-4,y-4,x+4,y+4,outline="#183153",width=2)
                c.create_text(x+9,y-10,text=label,anchor="w",fill="#183153")
        if self.focus is not None:
            px,py=self.screen(*self.focus)
            c.create_rectangle(px-s/2+2,py-s/2+2,px+s/2-2,py+s/2-2,
                               outline="#172d45",width=3)
