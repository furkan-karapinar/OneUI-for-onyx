// xmos: Samsung DeX "telefonu touchpad olarak kullan" icin sanal sec_touchpad aygiti.
// Samsung InputReader adi "sec_touchpad" olan aygitin yolunu InputDispatcher'a verir;
// dispatcher touchpad dokunuslarini bu aygitin evdev dugumune MT olaylari olarak yazar.
#include <fcntl.h>
#include <linux/uinput.h>
#include <string.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/ioctl.h>
static void abs_setup(int fd,int code,int max,int res){
  struct uinput_abs_setup a; memset(&a,0,sizeof a);
  a.code=code; a.absinfo.minimum=0; a.absinfo.maximum=max; a.absinfo.resolution=res;
  ioctl(fd,UI_ABS_SETUP,&a); ioctl(fd,UI_SET_ABSBIT,code);
}
int main(int argc,char**argv){
  int W=argc>2?atoi(argv[1]):1280, H=argc>2?atoi(argv[2]):2772;
  int fd=open("/dev/uinput",O_WRONLY|O_NONBLOCK);
  if(fd<0){perror("uinput");return 1;}
  ioctl(fd,UI_SET_EVBIT,EV_KEY); ioctl(fd,UI_SET_EVBIT,EV_ABS); ioctl(fd,UI_SET_EVBIT,EV_SYN);
  int keys[]={BTN_LEFT,BTN_TOUCH,BTN_TOOL_FINGER,BTN_TOOL_DOUBLETAP,BTN_TOOL_TRIPLETAP,BTN_TOOL_QUADTAP};
  for(unsigned i=0;i<sizeof keys/sizeof*keys;i++) ioctl(fd,UI_SET_KEYBIT,keys[i]);
  ioctl(fd,UI_SET_PROPBIT,INPUT_PROP_POINTER);
  abs_setup(fd,ABS_X,W-1,12); abs_setup(fd,ABS_Y,H-1,12);
  abs_setup(fd,ABS_MT_SLOT,9,0); abs_setup(fd,ABS_MT_TRACKING_ID,65535,0);
  abs_setup(fd,ABS_MT_POSITION_X,W-1,12); abs_setup(fd,ABS_MT_POSITION_Y,H-1,12);
  struct uinput_setup s; memset(&s,0,sizeof s);
  s.id.bustype=BUS_VIRTUAL; s.id.vendor=0x04e8; s.id.product=0xa000; s.id.version=1;
  strcpy(s.name,"sec_touchpad");
  if(ioctl(fd,UI_DEV_SETUP,&s)<0||ioctl(fd,UI_DEV_CREATE)<0){perror("create");return 1;}
  for(;;) pause();
}
