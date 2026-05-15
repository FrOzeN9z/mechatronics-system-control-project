#include <REG52.H>

typedef unsigned char u8;
typedef unsigned int  u16;

/*
 * Servo only.
 *
 * Assumptions:
 * 1. Classic C51 core, 11.0592 MHz crystal, 12T mode.
 * 2. Timer0 interrupt period is about 100 us.
 * 3. Servo frame period = 200 ticks -> about 20 ms.
 *
 * Pin suggestion:
 * P1.3 -> Servo signal
 *
 * Hardware notes:
 * 1. Use an external 5 V supply for the servo.
 * 2. Connect servo GND and MCU GND together.
 * 3. Do not power the servo directly from the MCU pin.
 */

sbit SERVO_PIN = P1^3;

volatile u16 g_servo_frame_tick = 0;
volatile u8  g_servo_high_ticks = 15;    /* 1.5 ms */

void DelayMs(u16 ms)
{
    u16 i, j;
    for (i = 0; i < ms; i++)
    {
        for (j = 0; j < 110; j++)
        {
            ;
        }
    }
}

void Timer0_Init(void)
{
    TMOD &= 0xF0;
    TMOD |= 0x01;

    /* 11.0592 MHz, 12T, about 100 us interrupt */
    TH0 = 0xFF;
    TL0 = 0xA4;

    ET0 = 1;
    EA  = 1;
    TR0 = 1;
}

void Timer0_ISR(void) interrupt 1
{
    TH0 = 0xFF;
    TL0 = 0xA4;

    if (g_servo_frame_tick == 0)
    {
        SERVO_PIN = 1;
    }

    g_servo_frame_tick++;

    if (g_servo_frame_tick >= g_servo_high_ticks)
    {
        SERVO_PIN = 0;
    }

    if (g_servo_frame_tick >= 200)
    {
        g_servo_frame_tick = 0;
    }
}

void Servo_SetPulseUs(u16 pulse_us)
{
    u8 ticks;

    if (pulse_us < 1000)
    {
        pulse_us = 1000;
    }
    if (pulse_us > 2000)
    {
        pulse_us = 2000;
    }

    ticks = pulse_us / 100;
    if ((pulse_us % 100) >= 50)
    {
        ticks++;
    }

    EA = 0;
    g_servo_high_ticks = ticks;
    EA = 1;
}

void Servo_SetAngle(u8 angle)
{
    u16 pulse_us;

    if (angle > 180)
    {
        angle = 180;
    }

    pulse_us = 1000 + ((u16)angle * 1000) / 180;
    Servo_SetPulseUs(pulse_us);
}

void main(void)
{
    SERVO_PIN = 0;
    Timer0_Init();

    while (1)
    {
        Servo_SetAngle(0);
        DelayMs(1000);

        Servo_SetAngle(90);
        DelayMs(1000);

        Servo_SetAngle(180);
        DelayMs(1000);
    }
}
