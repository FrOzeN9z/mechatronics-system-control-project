#include <REG52.H>

typedef signed char   s8;
typedef unsigned char u8;
typedef unsigned int  u16;

/*
 * DC motor only.
 *
 * Assumptions:
 * 1. Classic C51 core, 11.0592 MHz crystal, 12T mode.
 * 2. Timer0 interrupt period is about 100 us.
 * 3. Software PWM period = 100 ticks -> about 10 ms -> about 100 Hz.
 *
 * Pin suggestion:
 * P1.4 -> Motor IN1
 * P1.5 -> Motor IN2
 * P1.6 -> Motor ENA/PWM
 *
 * Hardware notes:
 * 1. Use an H-bridge driver such as L298N or TB6612 for the DC motor.
 * 2. The motor power must come from the driver board supply.
 * 3. Connect the driver GND and MCU GND together.
 */

sbit MOTOR_IN1 = P1^4;
sbit MOTOR_IN2 = P1^5;
sbit MOTOR_PWM = P1^6;

volatile u8  g_pwm_counter = 0;
volatile u8  g_pwm_duty = 0;             /* 0~100 */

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

    /* DC motor software PWM */
    g_pwm_counter++;
    if (g_pwm_counter >= 100)
    {
        g_pwm_counter = 0;
    }

    if ((g_pwm_duty > 0) && (g_pwm_counter < g_pwm_duty))
    {
        MOTOR_PWM = 1;
    }
    else
    {
        MOTOR_PWM = 0;
    }
}

void Motor_Stop(void)
{
    EA = 0;
    g_pwm_duty = 0;
    EA = 1;

    MOTOR_IN1 = 0;
    MOTOR_IN2 = 0;
}

void Motor_SetSpeedPercent(s8 speed_percent)
{
    u8 duty;

    if (speed_percent > 100)
    {
        speed_percent = 100;
    }
    if (speed_percent < -100)
    {
        speed_percent = -100;
    }

    if (speed_percent == 0)
    {
        Motor_Stop();
        return;
    }

    if (speed_percent > 0)
    {
        MOTOR_IN1 = 1;
        MOTOR_IN2 = 0;
        duty = (u8)speed_percent;
    }
    else
    {
        MOTOR_IN1 = 0;
        MOTOR_IN2 = 1;
        duty = (u8)(-speed_percent);
    }

    EA = 0;
    g_pwm_duty = duty;
    EA = 1;
}

void main(void)
{
    MOTOR_IN1 = 0;
    MOTOR_IN2 = 0;
    MOTOR_PWM = 0;

    Timer0_Init();

    while (1)
    {
        Motor_SetSpeedPercent(40);
        DelayMs(2000);

        Motor_SetSpeedPercent(80);
        DelayMs(2000);

        Motor_SetSpeedPercent(-60);
        DelayMs(2000);

        Motor_Stop();
        DelayMs(1500);
    }
}
